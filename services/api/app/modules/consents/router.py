"""Consent lifecycle endpoints: Sec 6 grant/deny/withdraw, Sec 7(a) cessation, and separate deletion."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.core.deps import (
    CurrentCitizenDep,
    DbSessionDep,
    SecurityStoreDep,
    SettingsDep,
)
from app.core.security import (
    canonical_json_bytes,
    compute_pairwise_subject_id,
    sha256_hex,
)
from app.db.base import utc_now
from app.db.models import (
    ConsentPurpose,
    Fiduciary,
    UserConsent,
    WebhookDelivery,
)
from app.db.session import get_db_manager
from app.modules.audit.service import append_audit_event
from app.modules.dashboard.exposure import compute_privacy_exposure_index
from app.modules.webhooks.service import dispatch_single_delivery, get_active_signing_key
from app.schemas import (
    ConsentToggleRequest,
    ConsentToggleResponse,
    DeletionRequestBody,
    DeletionRequestResponse,
)


router = APIRouter(prefix="/api/consents", tags=["Consent Lifecycle"])


async def _run_background_dispatch(delivery_id: str, settings) -> None:
    mgr = get_db_manager()
    await dispatch_single_delivery(
        mgr.session_factory, delivery_id=delivery_id, settings=settings
    )


@router.post("/toggle", response_model=ConsentToggleResponse)
async def toggle_consent(
    payload: ConsentToggleRequest,
    background_tasks: BackgroundTasks,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
    sec_store: SecurityStoreDep,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
):
    uid = principal.user.id
    body_hash = sha256_hex(canonical_json_bytes(payload.model_dump()))
    cached = await sec_store.get_idempotency_record(f"toggle:{uid}", idempotency_key)
    if cached:
        if cached["body_hash"] != body_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error_code": "IDEMPOTENCY_KEY_CONFLICT",
                    "message": "Idempotency-Key reused with a different request payload.",
                },
            )
        return JSONResponse(status_code=cached["status_code"], content=cached["response_body"])

    # Normalize Sec 7(a) alias
    action = (
        "INDICATE_NON_CONSENT"
        if payload.action == "REQUEST_CESSATION"
        else payload.action
    )

    stmt = (
        select(UserConsent, ConsentPurpose, Fiduciary)
        .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
        .join(Fiduciary, ConsentPurpose.fiduciary_id == Fiduciary.id)
        .where(UserConsent.user_id == uid, ConsentPurpose.id == payload.purpose_id)
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(of=UserConsent)

    row = (await db.execute(stmt)).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "PURPOSE_OR_CONSENT_NOT_FOUND",
                "message": "Requested purpose does not exist for this citizen.",
            },
        )
    consent, purpose, fid = row

    # Orthogonal Processing Basis Enforcement (ADR-014)
    if action in ("GRANT", "DENY", "WITHDRAW") and purpose.processing_basis != "CONSENT":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "INVALID_PROCESSING_BASIS_FOR_WITHDRAWAL",
                "message": (
                    f"Action {action} applies strictly to CONSENT-based processing; "
                    f"purpose '{purpose.purpose_code}' runs under {purpose.processing_basis} ({purpose.legitimate_use_subground})."
                ),
            },
        )
    if action == "INDICATE_NON_CONSENT":
        if purpose.processing_basis != "LEGITIMATE_USE" or purpose.legitimate_use_subground != "SEC_7A_VOLUNTARY":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "error_code": "SEC7A_NON_CONSENT_NOT_APPLICABLE",
                    "message": (
                        "Section 7(a) indication of non-consent / cessation applies specifically "
                        "to voluntary-provision Legitimate Use (SEC_7A_VOLUNTARY)."
                    ),
                },
            )

    now = utc_now()
    prior_state = {
        "consent_status": consent.consent_status,
        "processing_status": consent.processing_status,
        "deletion_status": consent.deletion_status,
        "retention_status": consent.retention_status,
    }
    correlation_id = str(uuid.uuid4())
    queue_webhook = False
    webhook_event_type = ""
    audit_action = ""
    http_status = status.HTTP_202_ACCEPTED
    receipt_type: str | None = None

    if action == "WITHDRAW":
        if consent.consent_status != "GRANTED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error_code": "INVALID_STATE_TRANSITION",
                    "message": f"Cannot withdraw consent from state '{consent.consent_status}'.",
                },
            )
        consent.consent_status = "WITHDRAWAL_REQUESTED"
        consent.processing_status = "PAUSED"
        consent.retention_status = (
            "FIDUCIARY_LEGAL_HOLD"
            if purpose.retention_constraint == "STATUTORY_RETENTION_HOLD"
            else "STATUTORY_AUDIT_7YR"
        )
        consent.webhook_delivery_status = "PENDING"
        consent.withdrawn_at = now
        consent.reason_code = payload.reason_code
        queue_webhook = True
        webhook_event_type = "consent.withdrawal"
        audit_action = "WITHDRAWAL_REQUESTED"
        http_status = status.HTTP_202_ACCEPTED

    elif action == "INDICATE_NON_CONSENT":
        if consent.consent_status != "GRANTED":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error_code": "INVALID_STATE_TRANSITION",
                    "message": f"Cannot indicate non-consent from state '{consent.consent_status}'.",
                },
            )
        consent.consent_status = "NON_CONSENT_REQUESTED"
        consent.processing_status = "PAUSED"
        consent.retention_status = "STATUTORY_AUDIT_7YR"
        consent.webhook_delivery_status = "PENDING"
        consent.withdrawn_at = now
        consent.reason_code = payload.reason_code
        queue_webhook = True
        webhook_event_type = "legitimate_use.non_consent"
        audit_action = "SEC7A_NON_CONSENT_INDICATED"
        http_status = status.HTTP_202_ACCEPTED

    elif action == "GRANT":
        if consent.consent_status not in ("NOT_GRANTED", "CONSENT_DENIED", "WITHDRAWN", "EXPIRED"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error_code": "INVALID_STATE_TRANSITION",
                    "message": f"Cannot grant consent from state '{consent.consent_status}'.",
                },
            )
        consent.consent_status = "GRANTED"
        consent.processing_status = "ACTIVE"
        consent.deletion_status = "NONE"
        consent.retention_status = "STATUTORY_AUDIT_7YR"
        consent.webhook_delivery_status = "PENDING"
        consent.granted_at = now
        consent.reason_code = payload.reason_code
        queue_webhook = True
        webhook_event_type = "consent.granted"
        audit_action = "CONSENT_GRANTED"
        http_status = status.HTTP_200_OK
        receipt_type = "GRANT_RECEIPT"

    elif action == "DENY":
        if consent.consent_status not in ("NOT_GRANTED", "WITHDRAWN", "EXPIRED"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error_code": "INVALID_STATE_TRANSITION",
                    "message": f"Cannot deny consent from state '{consent.consent_status}'.",
                },
            )
        consent.consent_status = "CONSENT_DENIED"
        consent.processing_status = "NOT_STARTED"
        consent.deletion_status = "NONE"
        consent.retention_status = "STATUTORY_AUDIT_7YR"
        consent.webhook_delivery_status = "NOT_APPLICABLE"
        consent.reason_code = payload.reason_code
        queue_webhook = False
        audit_action = "CONSENT_DENIED"
        http_status = status.HTTP_200_OK
        receipt_type = "GRANT_RECEIPT"

    consent.version += 1
    consent.updated_at = now
    new_state = {
        "consent_status": consent.consent_status,
        "processing_status": consent.processing_status,
        "deletion_status": consent.deletion_status,
        "retention_status": consent.retention_status,
        "processing_basis": purpose.processing_basis,
        "legitimate_use_subground": purpose.legitimate_use_subground,
        "reason_code": payload.reason_code,
    }
    audit_ev, _receipt = await append_audit_event(
        db,
        settings=settings,
        user_id=uid,
        fiduciary_id=fid.id,
        consent_id=consent.id,
        correlation_id=correlation_id,
        actor_type="CITIZEN",
        actor_id=uid,
        action=audit_action,
        prior_state=prior_state,
        new_state=new_state,
        notice_version_id=consent.notice_version_id or purpose.default_notice_version_id,
        notice_snapshot_hash=consent.notice_snapshot_hash,
        webhook_status=consent.webhook_delivery_status,
        issue_receipt_type=receipt_type,
        fiduciary_slug=fid.slug,
        purpose_code=purpose.purpose_code,
        processing_basis=purpose.processing_basis,
    )

    delivery_id: str | None = None
    if queue_webhook:
        out_kid, _sec = await get_active_signing_key(db, settings, fid.slug, "OUTBOUND")
        pairwise_id = compute_pairwise_subject_id(
            uid, fid.slug, settings.pairwise_subject_key
        )
        delivery_id = str(uuid.uuid4())
        req_payload = {
            "event_type": webhook_event_type,
            "correlation_id": correlation_id,
            "fiduciary_slug": fid.slug,
            "pairwise_subject_id": pairwise_id,
            "purpose_code": purpose.purpose_code,
            "processing_basis": purpose.processing_basis,
            "notice_version_id": consent.notice_version_id or purpose.default_notice_version_id,
            "notice_snapshot_hash": consent.notice_snapshot_hash,
            "consent_id": consent.id,
            "consent_status": consent.consent_status,
            "key_id": out_kid,
            "timestamp": now.isoformat(),
        }
        db.add(
            WebhookDelivery(
                id=delivery_id,
                correlation_id=correlation_id,
                audit_event_id=audit_ev.id,
                user_id=uid,
                consent_id=consent.id,
                fiduciary_id=fid.id,
                event_type=webhook_event_type,
                target_url=fid.webhook_url,
                request_payload=req_payload,
                key_id=out_kid,
                idempotency_key=f"outbox:{fid.slug}:{idempotency_key}",
                nonce=str(uuid.uuid4()),
                attempt_count=0,
                max_attempts=5,
                status="PENDING",
                next_retry_at=now,
                created_at=now,
                updated_at=now,
            )
        )

    await db.flush()

    all_pairs = (
        await db.execute(
            select(UserConsent, ConsentPurpose)
            .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
            .where(UserConsent.user_id == uid)
        )
    ).all()
    exposure = compute_privacy_exposure_index([(uc, p) for uc, p in all_pairs])

    await db.commit()

    if delivery_id and settings.inline_outbox_dispatch:
        background_tasks.add_task(_run_background_dispatch, delivery_id, settings)

    disclaimer = (
        "Consent withdrawal or Section 7(a) cessation stops the targeted processing pipeline in this simulated fiduciary. "
        "It does NOT claim instant erasure of records subject to statutory retention, and AETHER '27 is an unregistered hackathon prototype."
    )
    resp_obj = ConsentToggleResponse(
        user_consent_id=consent.id,
        correlation_id=correlation_id,
        processing_basis=purpose.processing_basis,  # type: ignore[arg-type]
        legitimate_use_subground=purpose.legitimate_use_subground,  # type: ignore[arg-type]
        service_criticality=purpose.service_criticality,  # type: ignore[arg-type]
        retention_constraint=purpose.retention_constraint,  # type: ignore[arg-type]
        notice_version_id=consent.notice_version_id or purpose.default_notice_version_id,
        consent_status=consent.consent_status,  # type: ignore[arg-type]
        processing_status=consent.processing_status,  # type: ignore[arg-type]
        deletion_status=consent.deletion_status,  # type: ignore[arg-type]
        retention_status=consent.retention_status,  # type: ignore[arg-type]
        webhook_delivery_status=consent.webhook_delivery_status,  # type: ignore[arg-type]
        updated_privacy_exposure_index=exposure.index,
        audit_event_id=audit_ev.id,
        disclaimer=disclaimer,
    )
    resp_dict = resp_obj.model_dump(mode="json")
    await sec_store.set_idempotency_record(
        f"toggle:{uid}", idempotency_key, body_hash, http_status, resp_dict
    )
    return JSONResponse(status_code=http_status, content=resp_dict)


@router.post("/delete-request", response_model=DeletionRequestResponse)
async def request_deletion(
    payload: DeletionRequestBody,
    background_tasks: BackgroundTasks,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
    sec_store: SecurityStoreDep,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
):
    uid = principal.user.id
    body_hash = sha256_hex(canonical_json_bytes(payload.model_dump()))
    cached = await sec_store.get_idempotency_record(f"delete:{uid}", idempotency_key)
    if cached:
        if cached["body_hash"] != body_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error_code": "IDEMPOTENCY_KEY_CONFLICT",
                    "message": "Idempotency-Key reused with a different deletion payload.",
                },
            )
        return JSONResponse(status_code=cached["status_code"], content=cached["response_body"])

    stmt = (
        select(UserConsent, ConsentPurpose, Fiduciary)
        .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
        .join(Fiduciary, ConsentPurpose.fiduciary_id == Fiduciary.id)
        .where(UserConsent.user_id == uid, ConsentPurpose.id == payload.purpose_id)
    )
    row = (await db.execute(stmt)).first()
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "PURPOSE_NOT_FOUND",
                "message": "Consent purpose not found for this citizen.",
            },
        )
    consent, purpose, fid = row
    now = utc_now()
    correlation_id = str(uuid.uuid4())

    # Statutory Legal Hold Gate (Rule 8(7) / Tax / Telecom Licensing)
    if (
        purpose.retention_constraint == "STATUTORY_RETENTION_HOLD"
        or consent.retention_status == "FIDUCIARY_LEGAL_HOLD"
        or purpose.legal_hold_reason is not None
    ):
        consent.deletion_status = "BLOCKED_BY_LEGAL_HOLD"
        consent.retention_status = "FIDUCIARY_LEGAL_HOLD"
        await append_audit_event(
            db,
            settings=settings,
            user_id=uid,
            fiduciary_id=fid.id,
            consent_id=consent.id,
            correlation_id=correlation_id,
            actor_type="SYSTEM",
            actor_id="retention-policy-engine",
            action="DELETION_BLOCKED_BY_LEGAL_HOLD",
            prior_state={"deletion_status": consent.deletion_status},
            new_state={
                "deletion_status": "BLOCKED_BY_LEGAL_HOLD",
                "retention_status": "FIDUCIARY_LEGAL_HOLD",
                "legal_hold_reason": purpose.legal_hold_reason,
                "legal_hold_basis": purpose.legal_hold_basis,
            },
            notice_version_id=consent.notice_version_id,
            notice_snapshot_hash=consent.notice_snapshot_hash,
            webhook_status="NOT_APPLICABLE",
            fiduciary_slug=fid.slug,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "DELETION_BLOCKED_BY_LEGAL_HOLD",
                "message": purpose.legal_hold_reason
                or "Record is under active statutory legal hold.",
                "correlation_id": correlation_id,
                "details": {
                    "legal_hold_basis": purpose.legal_hold_basis,
                    "legal_hold_expires_at": (
                        purpose.legal_hold_expires_at.isoformat()
                        if purpose.legal_hold_expires_at
                        else None
                    ),
                },
            },
        )

    if consent.consent_status not in ("WITHDRAWN", "NON_CONSENT_INDICATED", "EXPIRED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_code": "WITHDRAWAL_REQUIRED_BEFORE_ERASURE",
                "message": "Withdraw consent or indicate non-consent before requesting data erasure.",
            },
        )

    prior_state = {"deletion_status": consent.deletion_status}
    consent.deletion_status = "DELETION_REQUESTED"
    consent.deletion_requested_at = now
    consent.webhook_delivery_status = "PENDING"
    consent.updated_at = now

    audit_ev, _r = await append_audit_event(
        db,
        settings=settings,
        user_id=uid,
        fiduciary_id=fid.id,
        consent_id=consent.id,
        correlation_id=correlation_id,
        actor_type="CITIZEN",
        actor_id=uid,
        action="DELETION_REQUESTED",
        prior_state=prior_state,
        new_state={
            "deletion_status": "DELETION_REQUESTED",
            "retention_status": consent.retention_status,
        },
        notice_version_id=consent.notice_version_id,
        notice_snapshot_hash=consent.notice_snapshot_hash,
        webhook_status="PENDING",
        fiduciary_slug=fid.slug,
    )

    out_kid, _sec = await get_active_signing_key(db, settings, fid.slug, "OUTBOUND")
    pairwise_id = compute_pairwise_subject_id(
        uid, fid.slug, settings.pairwise_subject_key
    )
    delivery_id = str(uuid.uuid4())
    req_payload = {
        "event_type": "deletion.requested",
        "correlation_id": correlation_id,
        "fiduciary_slug": fid.slug,
        "pairwise_subject_id": pairwise_id,
        "purpose_code": purpose.purpose_code,
        "processing_basis": purpose.processing_basis,
        "notice_version_id": consent.notice_version_id,
        "notice_snapshot_hash": consent.notice_snapshot_hash,
        "consent_id": consent.id,
        "consent_status": consent.consent_status,
        "key_id": out_kid,
        "timestamp": now.isoformat(),
    }
    db.add(
        WebhookDelivery(
            id=delivery_id,
            correlation_id=correlation_id,
            audit_event_id=audit_ev.id,
            user_id=uid,
            consent_id=consent.id,
            fiduciary_id=fid.id,
            event_type="deletion.requested",
            target_url=fid.webhook_url,
            request_payload=req_payload,
            key_id=out_kid,
            idempotency_key=f"outbox-del:{fid.slug}:{idempotency_key}",
            nonce=str(uuid.uuid4()),
            attempt_count=0,
            max_attempts=5,
            status="PENDING",
            next_retry_at=now,
            created_at=now,
            updated_at=now,
        )
    )
    await db.commit()

    if settings.inline_outbox_dispatch:
        background_tasks.add_task(_run_background_dispatch, delivery_id, settings)

    resp_obj = DeletionRequestResponse(
        user_consent_id=consent.id,
        correlation_id=correlation_id,
        deletion_status=consent.deletion_status,  # type: ignore[arg-type]
        webhook_delivery_status="PENDING",
        audit_event_id=audit_ev.id,
        disclaimer=(
            "Simulated deletion request queued. Simulated acknowledgement never guarantees real-world enterprise erasure, "
            "and Rule 4 Consent Manager audit metadata remains retained for 7 years."
        ),
    )
    resp_dict = resp_obj.model_dump(mode="json")
    await sec_store.set_idempotency_record(
        f"delete:{uid}", idempotency_key, body_hash, status.HTTP_202_ACCEPTED, resp_dict
    )
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=resp_dict)
