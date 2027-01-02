"""Supporting RBAC-protected DPO/Auditor/Admin console API routes (non-PII)."""
from __future__ import annotations

import secrets
import uuid
from typing import Annotated, Any

import httpx
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy import func, select

from app.core.deps import (
    AdminPrincipal,
    DbSessionDep,
    SecurityStoreDep,
    SettingsDep,
    require_admin_roles,
)
from app.core.security import create_admin_jwt
from app.db.base import utc_now
from app.db.models import (
    AdminOperator,
    AuditAnchorDelivery,
    AuditEvent,
    AuditHashRoot,
    Base,
    Fiduciary,
    WebhookDelivery,
    WebhookKeyState,
)
from app.db.seed import seed_demo_data
from app.db.session import get_db_manager
from app.modules.ai_scanner.providers import get_ai_registry
from app.modules.audit.service import (
    get_anchor_health_summary,
    process_single_anchor_delivery,
    seal_global_merkle_checkpoint,
)
from app.modules.audit.signer import get_signing_key_status_map
from app.modules.webhooks.service import dispatch_single_delivery
from app.schemas import (
    AdminLoginRequest,
    AdminSession,
    FaultToggleRequest,
    RevokeKeyRequest,
    RotateKeyRequest,
    WebhookStatus,
)


router = APIRouter(prefix="/api/admin", tags=["Admin Console (Supporting)"])
_ph = PasswordHasher()


async def _run_admin_retry_dispatch(delivery_id: str, settings) -> None:
    mgr = get_db_manager()
    await dispatch_single_delivery(
        mgr.session_factory, delivery_id=delivery_id, settings=settings
    )


@router.post("/auth/login", response_model=AdminSession)
async def admin_login(
    payload: AdminLoginRequest,
    response: Response,
    db: DbSessionDep,
    settings: SettingsDep,
    sec_store: SecurityStoreDep,
) -> AdminSession:
    allowed = await sec_store.check_rate_limit(f"admin_login:{payload.username}", 15)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error_code": "ADMIN_LOGIN_RATE_LIMITED",
                "message": "Too many login attempts; retry shortly.",
            },
        )
    operator = (
        await db.execute(
            select(AdminOperator).where(AdminOperator.username == payload.username)
        )
    ).scalar_one_or_none()
    if not operator or not operator.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "INVALID_ADMIN_CREDENTIALS", "message": "Invalid credentials."},
        )
    try:
        _ph.verify(operator.password_hash, payload.password)
    except VerifyMismatchError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "INVALID_ADMIN_CREDENTIALS", "message": "Invalid credentials."},
        ) from exc

    operator.last_login_at = utc_now()
    await db.commit()

    token, _jti = create_admin_jwt(
        operator_id=operator.id,
        username=operator.username,
        role=operator.role,
        settings=settings,
    )
    csrf_token = secrets.token_urlsafe(24)
    is_prod = settings.app_env.lower() == "production"
    response.set_cookie(
        key="aether_admin_session",
        value=token,
        httponly=True,
        samesite="lax",
        secure=is_prod,
        max_age=settings.admin_jwt_ttl_seconds,
        path="/",
    )
    response.set_cookie(
        key="aether_csrf",
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=is_prod,
        max_age=settings.admin_jwt_ttl_seconds,
        path="/",
    )
    response.headers["X-Aether-Admin-Token"] = token
    return AdminSession(
        operator_id=operator.id,
        username=operator.username,
        role=operator.role,  # type: ignore[arg-type]
        csrf_token=csrf_token,
    )


@router.get("/fiduciaries/health")
async def get_admin_fiduciaries_health(
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("DPO_VIEWER", "AUDITOR", "ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    fids = (await db.execute(select(Fiduciary).order_by(Fiduciary.slug.asc()))).scalars().all()
    key_states = (await db.execute(select(WebhookKeyState))).scalars().all()

    summary: list[dict[str, Any]] = []
    for f in fids:
        counts_rows = (
            await db.execute(
                select(WebhookDelivery.status, func.count(WebhookDelivery.id))
                .where(WebhookDelivery.fiduciary_id == f.id)
                .group_by(WebhookDelivery.status)
            )
        ).all()
        counts = {st: int(cnt) for st, cnt in counts_rows}
        fid_keys = [
            {"direction": k.direction, "kid": k.kid, "status": k.status}
            for k in key_states
            if k.fiduciary_slug == f.slug
        ]
        summary.append(
            {
                "fiduciary_id": f.id,
                "slug": f.slug,
                "name": f.name,
                "is_simulated": f.is_simulated,
                "webhook_counts": counts,
                "dlq_count": counts.get("FAILED_DLQ", 0),
                "keys": fid_keys,
            }
        )
    ai_health = get_ai_registry().get_health(settings)
    return {
        "is_simulated_environment": True,
        "ai_privacy_gate": {
            "active_provider": ai_health.active_provider,
            "provider_mode": ai_health.provider_mode,
            "provider_status": ai_health.status,
            "gemini_enabled": ai_health.external_provider_enabled,
            "gemini_citizen_workflow_approved": ai_health.citizen_workflow_approved,
            "live_gemini_eligible": ai_health.live_gemini_eligible,
            "gemini_tier_mode": ai_health.gemini_tier_mode,
            "ai_dpa_verified": ai_health.ai_dpa_verified,
            "ocr_pii_masking_enabled": ai_health.ocr_masking_enabled,
            "circuit_state": ai_health.circuit_state,
            "model_id": ai_health.model_id,
            "blocking_reasons": ai_health.blocking_reasons,
        },
        "fiduciaries": summary,
    }


@router.get("/webhooks/deliveries")
async def list_webhook_deliveries(
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("DPO_VIEWER", "AUDITOR", "ADMIN"))],
    db: DbSessionDep,
    status_filter: Annotated[WebhookStatus | None, Query(alias="status")] = None,
) -> dict[str, Any]:
    fids = {f.id: f.slug for f in (await db.execute(select(Fiduciary))).scalars().all()}
    stmt = select(WebhookDelivery).order_by(WebhookDelivery.created_at.desc()).limit(50)
    if status_filter:
        stmt = stmt.where(WebhookDelivery.status == status_filter)
    rows = (await db.execute(stmt)).scalars().all()
    items = [
        {
            "delivery_id": r.id,
            "correlation_id": r.correlation_id,
            "user_id": r.user_id,
            "fiduciary_slug": fids.get(r.fiduciary_id, "unknown"),
            "event_type": r.event_type,
            "status": r.status,
            "key_id": r.key_id,
            "attempt_count": r.attempt_count,
            "last_http_status": r.last_http_status,
            "last_error_code": r.last_error_code,
            "updated_at": r.updated_at.isoformat(),
        }
        for r in rows
    ]
    return {"items": items}


@router.post("/webhooks/{delivery_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_dlq_delivery(
    delivery_id: str,
    background_tasks: BackgroundTasks,
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("AUDITOR", "ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    delivery = await db.get(WebhookDelivery, delivery_id)
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error_code": "DELIVERY_NOT_FOUND", "message": "Webhook delivery not found."},
        )
    if delivery.status == "ACKNOWLEDGED":
        return {"status": "already_acknowledged", "delivery_id": delivery_id}

    delivery.status = "PENDING"
    delivery.next_retry_at = utc_now()
    delivery.last_error_code = None
    await db.commit()

    if settings.inline_outbox_dispatch:
        background_tasks.add_task(_run_admin_retry_dispatch, delivery.id, settings)
    return {"status": "requeued", "delivery_id": delivery.id, "idempotency_key": delivery.idempotency_key}


@router.get("/audit/events")
async def list_pseudonymous_audit_events(
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("DPO_VIEWER", "AUDITOR", "ADMIN"))],
    db: DbSessionDep,
) -> dict[str, Any]:
    fids = {f.id: f.slug for f in (await db.execute(select(Fiduciary))).scalars().all()}
    rows = (
        await db.execute(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(60))
    ).scalars().all()
    return {
        "items": [
            {
                "audit_event_id": r.id,
                "pseudonymous_user_id": r.user_id,
                "user_chain_seq": r.user_chain_seq,
                "fiduciary_slug": fids.get(r.fiduciary_id or "", "system"),
                "action": r.action,
                "webhook_status": r.webhook_status,
                "notice_version_id": r.notice_version_id,
                "event_hash": r.event_hash,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]
    }


async def _run_admin_anchor_dispatch(delivery_id: str, settings) -> None:
    mgr = get_db_manager()
    await process_single_anchor_delivery(
        mgr.session_factory, delivery_id=delivery_id, settings=settings
    )


@router.get("/audit/anchors")
async def get_admin_audit_anchors(
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("DPO_VIEWER", "AUDITOR", "ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    health_summary = await get_anchor_health_summary(db, settings=settings)
    key_meta = await get_signing_key_status_map(db, settings)
    deliveries = (
        await db.execute(
            select(AuditAnchorDelivery)
            .order_by(AuditAnchorDelivery.checkpoint_seq.desc())
            .limit(40)
        )
    ).scalars().all()
    root_ids = [d.root_id for d in deliveries]
    roots_map: dict[str, AuditHashRoot] = {}
    if root_ids:
        roots_rows = (
            await db.execute(select(AuditHashRoot).where(AuditHashRoot.id.in_(root_ids)))
        ).scalars().all()
        roots_map = {r.id: r for r in roots_rows}

    last_verified_at = None
    for d in deliveries:
        if d.status == "EXTERNAL_WORM_VERIFIED" and d.verified_at:
            last_verified_at = d.verified_at.isoformat()
            break
    if last_verified_at is None and deliveries:
        # Use local checkpoint timestamp strictly labeled under simulated mode
        if deliveries[0].status == "SIMULATED_LOCAL":
            last_verified_at = deliveries[0].created_at.isoformat()

    items = []
    for d in deliveries:
        root = roots_map.get(d.root_id)
        items.append(
            {
                "delivery_id": d.id,
                "root_id": d.root_id,
                "checkpoint_seq": d.checkpoint_seq,
                "provider_name": d.provider_name,
                "status": d.status,
                "merkle_root": root.root_hash if root else None,
                "event_count": root.event_count if root else 0,
                "from_global_seq": root.from_global_seq if root else None,
                "to_global_seq": root.to_global_seq if root else None,
                "key_id": root.key_id if root else health_summary["active_key_id"],
                "bucket_name": d.bucket_name,
                "object_key": d.object_key,
                "object_generation": d.object_generation,
                "retention_mode": d.retention_mode,
                "retention_expires_at": (
                    d.retention_expires_at.isoformat() if d.retention_expires_at else None
                ),
                "attempt_count": d.attempt_count,
                "max_attempts": d.max_attempts,
                "last_http_status": d.last_http_status,
                "last_error_code": d.last_error_code,
                "last_error_message": d.last_error_message,
                "verified_at": d.verified_at.isoformat() if d.verified_at else None,
                "updated_at": d.updated_at.isoformat(),
            }
        )

    return {
        "summary": {
            **health_summary,
            "last_anchor_activity_at": last_verified_at,
        },
        "signing_keys": list(key_meta.values()),
        "deliveries": items,
    }


@router.post("/audit/anchors/seal", status_code=status.HTTP_202_ACCEPTED)
async def seal_pending_audit_checkpoint(
    background_tasks: BackgroundTasks,
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("AUDITOR", "ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    res = await seal_global_merkle_checkpoint(db, settings=settings)
    if res is None:
        return {"status": "no_pending_events", "checkpoint_id": None}
    root, delivery = res
    await db.commit()
    if (
        settings.inline_outbox_dispatch
        and delivery.status == "EXTERNAL_WORM_PENDING"
    ):
        background_tasks.add_task(_run_admin_anchor_dispatch, delivery.id, settings)
    return {
        "status": delivery.status,
        "checkpoint_id": root.id,
        "checkpoint_seq": root.checkpoint_seq,
        "delivery_id": delivery.id,
        "event_count": root.event_count,
    }


@router.post("/audit/anchors/{delivery_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_audit_anchor_delivery(
    delivery_id: str,
    background_tasks: BackgroundTasks,
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("AUDITOR", "ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    delivery = await db.get(AuditAnchorDelivery, delivery_id)
    if not delivery:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "ANCHOR_DELIVERY_NOT_FOUND",
                "message": "Audit anchor delivery not found.",
            },
        )
    if delivery.status == "EXTERNAL_WORM_VERIFIED":
        return {"status": "already_verified", "delivery_id": delivery_id}

    if delivery.provider_name != "local_simulated":
        delivery.status = "EXTERNAL_WORM_PENDING"
        delivery.next_retry_at = utc_now()
        delivery.last_error_code = None
        delivery.last_error_message = None
        await db.commit()

    if settings.inline_outbox_dispatch:
        background_tasks.add_task(_run_admin_anchor_dispatch, delivery.id, settings)
    return {
        "status": "requeued",
        "delivery_id": delivery.id,
        "checkpoint_seq": delivery.checkpoint_seq,
    }


@router.patch("/simulator/{company}/faults")
async def toggle_simulator_faults(
    payload: FaultToggleRequest,
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("ADMIN"))],
    settings: SettingsDep,
    company: str = Path(..., pattern="^(reliance|best|tata)$"),
) -> dict[str, Any]:
    if not settings.demo_mode_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error_code": "FAULTS_DISABLED", "message": "Simulator fault injection requires DEMO_MODE_ENABLED=true."},
        )
    target = f"{settings.fiduciary_simulator_base_url.rstrip('/')}/mock/{company}/faults"
    async with httpx.AsyncClient(timeout=5.0) as client:
        resp = await client.patch(target, json=payload.model_dump(exclude_none=True))
    return resp.json()


@router.post("/webhooks/keys/rotate")
async def rotate_webhook_key(
    payload: RotateKeyRequest,
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    now = utc_now()
    existing_same = (
        await db.execute(select(WebhookKeyState).where(WebhookKeyState.kid == payload.new_kid))
    ).scalar_one_or_none()
    if existing_same:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error_code": "KID_ALREADY_EXISTS", "message": "Key ID already exists."},
        )
    current_active = (
        await db.execute(
            select(WebhookKeyState).where(
                WebhookKeyState.fiduciary_slug == payload.fiduciary_slug,
                WebhookKeyState.direction == payload.direction,
                WebhookKeyState.status == "ACTIVE",
            )
        )
    ).scalars().all()
    for row in current_active:
        row.status = "RETIRED_GRACE"
        row.retired_at = now

    new_row = WebhookKeyState(
        id=str(uuid.uuid4()),
        fiduciary_slug=payload.fiduciary_slug,
        direction=payload.direction,
        kid=payload.new_kid,
        status="ACTIVE",
        activated_at=now,
    )
    db.add(new_row)
    await db.commit()
    return {
        "fiduciary_slug": payload.fiduciary_slug,
        "direction": payload.direction,
        "active_kid": payload.new_kid,
        "retired_to_grace": [r.kid for r in current_active],
    }


@router.post("/webhooks/keys/{kid}/revoke")
async def revoke_webhook_key(
    kid: str,
    payload: RevokeKeyRequest,
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("ADMIN"))],
    db: DbSessionDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    key_row = (
        await db.execute(select(WebhookKeyState).where(WebhookKeyState.kid == kid))
    ).scalar_one_or_none()
    if not key_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error_code": "KID_NOT_FOUND", "message": f"Key '{kid}' not found."},
        )
    now = utc_now()
    key_row.status = "REVOKED"
    key_row.revoked_at = now
    key_row.revocation_reason = payload.revocation_reason

    quarantined = 0
    deliveries = (
        await db.execute(
            select(WebhookDelivery).where(
                WebhookDelivery.key_id == kid,
                WebhookDelivery.status.in_(["PENDING", "RETRYING"]),
            )
        )
    ).scalars().all()
    for d in deliveries:
        d.status = "FAILED_DLQ"
        d.last_error_code = "KEY_COMPROMISE_QUARANTINED"
        quarantined += 1
    await db.commit()

    # Best-effort notify simulator key revocation endpoint
    try:
        target = f"{settings.fiduciary_simulator_base_url.rstrip('/')}/mock/{key_row.fiduciary_slug}/keys/sync"
        async with httpx.AsyncClient(timeout=3.0) as client:
            await client.post(target, json={"kid": kid, "action": "REVOKE"})
    except Exception:
        pass

    return {
        "kid": kid,
        "status": "REVOKED",
        "quarantined_deliveries": quarantined,
    }


@router.post("/demo/reset")
async def admin_reset_demo(
    _admin: Annotated[AdminPrincipal, Depends(require_admin_roles("ADMIN"))],
    settings: SettingsDep,
) -> dict[str, Any]:
    if not settings.demo_mode_enabled or settings.app_env.lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error_code": "DEMO_RESET_FORBIDDEN", "message": "Demo reset disabled outside demo environments."},
        )
    # Call simulator /mock/reset
    try:
        async with httpx.AsyncClient(timeout=4.0) as client:
            await client.post(f"{settings.fiduciary_simulator_base_url.rstrip('/')}/mock/reset")
    except Exception:
        pass

    mgr = get_db_manager()
    if settings.is_sqlite:
        async with mgr.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)
        async with mgr.session_factory() as session:
            counts = await seed_demo_data(session, settings)
        return {"status": "reset_completed", "mode": "sqlite_local", "counts": counts}

    # On PostgreSQL, enforce least-privilege role separation cleanly: do not truncate audit_events as aether_app
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail={
            "error_code": "USE_OWNER_RESET_CLI",
            "message": "PostgreSQL runtime role preserves append-only immutability; run scripts/reset_demo_db.py with owner privileges.",
        },
    )
