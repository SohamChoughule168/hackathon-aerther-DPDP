from __future__ import annotations

import asyncio
import hashlib
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Literal

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Path, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import TenantSlug, get_settings
from app.models import (
    SimulatorFaultConfig,
    SimulatorIdempotencyKey,
    SimulatorNonce,
    SimulatorProcessingRecord,
    build_sim_engine,
    ensure_sim_tables,
    make_session_factory,
)
from app.security import (
    ACTIVE_INBOUND_KID_OVERRIDE,
    EXTRA_INBOUND_KEYS,
    REVOKED_KIDS,
    make_tx_ref,
    sign_inbound_ack,
    verify_outbound_signature,
)

settings = get_settings()
engine = build_sim_engine(settings.simulator_database_url)
SessionLocal = make_session_factory(engine)
# Runtime fault overrides (rate limit 429 + retry-after) avoiding schema drift on existing DB migrations
_EXTRA_FAULTS: dict[str, dict[str, Any]] = {}


class OutboundWebhookBody(BaseModel):
    model_config = ConfigDict(extra="ignore")
    event_type: Literal["consent.granted", "consent.withdrawal", "legitimate_use.non_consent", "deletion.requested"]
    correlation_id: str
    fiduciary_slug: str
    pairwise_subject_id: str
    purpose_code: str
    processing_basis: Literal["CONSENT", "LEGITIMATE_USE"]
    notice_version_id: str | None = None
    notice_snapshot_hash: str | None = None
    consent_id: str
    consent_status: str
    key_id: str
    timestamp: str


class FaultUpdateBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    force_503: bool | None = None
    force_429: bool | None = None
    retry_after_seconds: int | None = None
    artificial_delay_ms: int | None = None
    force_bad_ack_sig: bool | None = None
    skip_async_callback: bool | None = None


class SeedRecordItem(BaseModel):
    pairwise_subject_id: str
    purpose_code: str
    consent_id: str
    state: Literal["ACTIVE", "PAUSED", "DELETED", "LEGAL_HOLD_LOCKED"]
    is_legal_hold: bool = False


class SyncKeyBody(BaseModel):
    kid: str
    action: Literal["REVOKE", "ACTIVATE_INBOUND"]
    secret: str | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await ensure_sim_tables(engine)
    yield
    await engine.dispose()


app = FastAPI(
    title="AETHER '27 Fiduciary Simulator Service",
    version="2.1.0",
    description="Isolated simulated Reliance / BEST / Tata endpoints. NOT real company integrations.",
    lifespan=lifespan,
)


async def get_db() -> AsyncSession:
    async with SessionLocal() as session:
        yield session


@app.exception_handler(HTTPException)
async def http_exc_handler(_req: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "SIMULATOR_ERROR", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": detail}, headers=exc.headers)


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "service": "fiduciary-simulator",
        "tenants": ["reliance", "best", "tata"],
        "is_simulated": True,
        "is_registered_consent_manager": False,
    }


@app.get("/ready")
async def ready():
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        return {"ready": True, "database": "ok", "service": "fiduciary-simulator"}
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"ready": False, "database": "unreachable", "service": "fiduciary-simulator"},
        )


async def _send_async_callback(
    *,
    callback_url: str,
    ack_bytes: bytes,
    ack_kid: str,
    ack_sig: str,
    webhook_id: str,
    idempotency_key: str,
) -> None:
    try:
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
            await client.post(
                callback_url,
                content=ack_bytes,
                headers={
                    "Content-Type": "application/json",
                    "X-Webhook-Key-Id": ack_kid,
                    "X-Webhook-Signature": ack_sig,
                    "X-Webhook-Id": webhook_id,
                    "Idempotency-Key": f"ack:{idempotency_key}",
                },
            )
    except Exception:
        # Outbox also accepts sync ACK return if async callback URL is unreachable in standalone unit tests.
        pass


@app.post("/mock/{company}/webhook/consent")
async def receive_consent_webhook(
    request: Request,
    company: TenantSlug = Path(...),
    x_webhook_key_id: str | None = Header(default=None, alias="X-Webhook-Key-Id"),
    x_webhook_signature: str | None = Header(default=None, alias="X-Webhook-Signature"),
    x_webhook_id: str | None = Header(default=None, alias="X-Webhook-Id"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
):
    raw_body = await request.body()

    fault_row = (
        await db.execute(select(SimulatorFaultConfig).where(SimulatorFaultConfig.tenant_slug == company))
    ).scalar_one_or_none()
    extra_fault = _EXTRA_FAULTS.get(company, {})
    if fault_row and fault_row.artificial_delay_ms > 0:
        await asyncio.sleep(min(fault_row.artificial_delay_ms, 15000) / 1000.0)
    if extra_fault.get("force_429"):
        retry_after = max(1, min(int(extra_fault.get("retry_after_seconds") or 2), 60))
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "code": "SIMULATED_RATE_LIMITED",
                "message": f"Simulated 429 rate limit for {company}; retry after {retry_after}s.",
            },
            headers={"Retry-After": str(retry_after)},
        )
    if fault_row and fault_row.force_503:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "SIMULATED_TRANSIENT_FAILURE", "message": f"Simulated 503 outage for {company}."},
        )

    verify_outbound_signature(
        settings=settings,
        tenant=company,
        raw_body=raw_body,
        x_webhook_key_id=x_webhook_key_id,
        x_webhook_signature=x_webhook_signature,
    )

    if not x_webhook_id or not idempotency_key:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "MISSING_WEBHOOK_HEADERS", "message": "X-Webhook-Id and Idempotency-Key required."},
        )

    try:
        payload_dict = json.loads(raw_body.decode("utf-8"))
        payload = OutboundWebhookBody.model_validate(payload_dict)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "INVALID_WEBHOOK_PAYLOAD", "message": f"Payload schema validation failed: {exc}"},
        ) from exc

    if payload.fiduciary_slug != company:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "TENANT_MISMATCH", "message": f"Payload tenant '{payload.fiduciary_slug}' != '{company}'."},
        )

    now = datetime.now(timezone.utc)
    # Purge expired nonces opportunistically
    await db.execute(delete(SimulatorNonce).where(SimulatorNonce.expires_at < now))

    existing_nonce = (
        await db.execute(select(SimulatorNonce).where(SimulatorNonce.webhook_id == x_webhook_id))
    ).scalar_one_or_none()
    if existing_nonce:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "REPLAY_DETECTED", "message": "Duplicate X-Webhook-Id within replay window."},
        )

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    existing_idem = (
        await db.execute(
            select(SimulatorIdempotencyKey).where(
                SimulatorIdempotencyKey.tenant_slug == company,
                SimulatorIdempotencyKey.idempotency_key == idempotency_key,
            )
        )
    ).scalar_one_or_none()

    if existing_idem:
        if existing_idem.payload_hash != payload_hash:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"code": "IDEMPOTENCY_CONFLICT", "message": "Idempotency-Key reused with different body."},
            )
        # Record nonce to prevent replayed duplicate webhook IDs even on idempotent cache hit, then return cached ACK.
        db.add(SimulatorNonce(webhook_id=x_webhook_id, tenant_slug=company, expires_at=now + timedelta(seconds=settings.nonce_ttl_seconds)))
        await db.commit()
        cached_body = dict(existing_idem.response_body)
        raw_cached = json.dumps(cached_body, separators=(",", ":"), sort_keys=True).encode("utf-8")
        ack_kid, ack_sig = sign_inbound_ack(
            settings=settings,
            tenant=company,
            raw_body=raw_cached,
            corrupt_sig=bool(fault_row and fault_row.force_bad_ack_sig),
        )
        return Response(
            content=raw_cached,
            status_code=existing_idem.response_status,
            media_type="application/json",
            headers={"X-Webhook-Key-Id": ack_kid, "X-Webhook-Signature": ack_sig},
        )

    # Fetch or create virtual record inside simulator isolated store
    record = (
        await db.execute(
            select(SimulatorProcessingRecord).where(
                SimulatorProcessingRecord.tenant_slug == company,
                SimulatorProcessingRecord.pairwise_subject_id == payload.pairwise_subject_id,
                SimulatorProcessingRecord.purpose_code == payload.purpose_code,
            )
        )
    ).scalar_one_or_none()

    if not record:
        record = SimulatorProcessingRecord(
            tenant_slug=company,
            pairwise_subject_id=payload.pairwise_subject_id,
            purpose_code=payload.purpose_code,
            consent_id=payload.consent_id,
            state="ACTIVE",
            is_legal_hold=(payload.purpose_code in {"JIO_TELECOM_KYC", "BEST_ELECTRICITY_BILLING", "TATA_POWER_BILLING"}),
        )
        db.add(record)

    tx_ref = make_tx_ref(company, payload.correlation_id.replace("-", ""))

    if payload.event_type == "consent.withdrawal":
        record.state = "PAUSED"
        ack_event_type = "withdrawal.acknowledged"
    elif payload.event_type == "legitimate_use.non_consent":
        record.state = "PAUSED"
        ack_event_type = "non_consent.acknowledged"
    elif payload.event_type == "consent.granted":
        record.state = "ACTIVE"
        ack_event_type = "consent.acknowledged"
    else:  # deletion.requested
        if record.is_legal_hold:
            record.state = "LEGAL_HOLD_LOCKED"
            ack_event_type = "deletion.blocked_legal_hold"
        else:
            record.state = "DELETED"
            ack_event_type = "deletion.acknowledged"

    record.last_tx_ref = tx_ref
    record.updated_at = now

    prelim_ack: dict[str, Any] = {
        "event_type": ack_event_type,
        "correlation_id": payload.correlation_id,
        "fiduciary_slug": company,
        "consent_id": payload.consent_id,
        "processing_basis": payload.processing_basis,
        "simulator_state": record.state,
        "simulator_tx_ref": tx_ref,
        "key_id": "",
        "is_simulated": True,
        "acknowledged_at": now.isoformat(),
    }
    ack_kid, _ = sign_inbound_ack(settings=settings, tenant=company, raw_body=b"{}")
    prelim_ack["key_id"] = ack_kid
    ack_bytes = json.dumps(prelim_ack, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ack_kid, ack_sig = sign_inbound_ack(
        settings=settings,
        tenant=company,
        raw_body=ack_bytes,
        corrupt_sig=bool(fault_row and fault_row.force_bad_ack_sig),
    )

    db.add(SimulatorNonce(webhook_id=x_webhook_id, tenant_slug=company, expires_at=now + timedelta(seconds=settings.nonce_ttl_seconds)))
    db.add(
        SimulatorIdempotencyKey(
            tenant_slug=company,
            idempotency_key=idempotency_key,
            payload_hash=payload_hash,
            response_status=200,
            response_body=prelim_ack,
        )
    )
    await db.commit()

    skip_cb = bool(fault_row and fault_row.skip_async_callback) or (
        request.headers.get("x-sync-ack-handled", "").lower() == "true"
    )
    if not skip_cb:
        # Optional async callback notification for multi-process callers expecting webhook push
        asyncio.create_task(
            _send_async_callback(
                callback_url=settings.api_callback_url,
                ack_bytes=ack_bytes,
                ack_kid=ack_kid,
                ack_sig=ack_sig,
                webhook_id=str(uuid.uuid4()),
                idempotency_key=idempotency_key,
            )
        )

    return Response(
        content=ack_bytes,
        status_code=200,
        media_type="application/json",
        headers={
            "X-Webhook-Key-Id": ack_kid,
            "X-Webhook-Signature": ack_sig,
            "X-Webhook-Id": str(uuid.uuid4()),
            "Idempotency-Key": f"ack:{idempotency_key}",
        },
    )


@app.get("/mock/{company}/records")
async def list_records(company: TenantSlug, db: AsyncSession = Depends(get_db)):
    rows = (
        await db.execute(select(SimulatorProcessingRecord).where(SimulatorProcessingRecord.tenant_slug == company))
    ).scalars().all()
    fault = (
        await db.execute(select(SimulatorFaultConfig).where(SimulatorFaultConfig.tenant_slug == company))
    ).scalar_one_or_none()
    extra_fault = _EXTRA_FAULTS.get(company, {})
    return {
        "tenant": company,
        "is_simulated": True,
        "fault_config": {
            "force_503": fault.force_503 if fault else False,
            "force_429": bool(extra_fault.get("force_429", False)),
            "retry_after_seconds": int(extra_fault.get("retry_after_seconds", 2)),
            "artificial_delay_ms": fault.artificial_delay_ms if fault else 0,
            "force_bad_ack_sig": fault.force_bad_ack_sig if fault else False,
        },
        "records": [
            {
                "purpose_code": r.purpose_code,
                "pairwise_subject_id": r.pairwise_subject_id,
                "consent_id": r.consent_id,
                "state": r.state,
                "is_legal_hold": r.is_legal_hold,
                "last_tx_ref": r.last_tx_ref,
                "updated_at": r.updated_at.isoformat(),
            }
            for r in rows
        ],
    }


@app.patch("/mock/{company}/faults")
async def update_faults(company: TenantSlug, body: FaultUpdateBody, db: AsyncSession = Depends(get_db)):
    if not settings.demo_mode_enabled:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "Fault toggles disabled."})
    fault = (
        await db.execute(select(SimulatorFaultConfig).where(SimulatorFaultConfig.tenant_slug == company))
    ).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if not fault:
        fault = SimulatorFaultConfig(tenant_slug=company, updated_at=now)
        db.add(fault)
    if body.force_503 is not None:
        fault.force_503 = body.force_503
    if body.artificial_delay_ms is not None:
        fault.artificial_delay_ms = body.artificial_delay_ms
    if body.force_bad_ack_sig is not None:
        fault.force_bad_ack_sig = body.force_bad_ack_sig
    if body.skip_async_callback is not None:
        fault.skip_async_callback = body.skip_async_callback
    extra_fault = _EXTRA_FAULTS.setdefault(company, {"force_429": False, "retry_after_seconds": 2})
    if body.force_429 is not None:
        extra_fault["force_429"] = bool(body.force_429)
    if body.retry_after_seconds is not None:
        extra_fault["retry_after_seconds"] = max(1, min(int(body.retry_after_seconds), 60))
    fault.updated_at = now
    await db.commit()
    return {
        "tenant": company,
        "force_503": fault.force_503,
        "force_429": bool(extra_fault.get("force_429", False)),
        "retry_after_seconds": int(extra_fault.get("retry_after_seconds", 2)),
        "artificial_delay_ms": fault.artificial_delay_ms,
        "force_bad_ack_sig": fault.force_bad_ack_sig,
    }


@app.post("/mock/{company}/keys/sync")
async def sync_key_state(company: TenantSlug, body: SyncKeyBody):
    if body.action == "REVOKE":
        REVOKED_KIDS.add(body.kid)
    elif body.action == "ACTIVATE_INBOUND" and body.secret:
        REVOKED_KIDS.discard(body.kid)
        EXTRA_INBOUND_KEYS[(company, body.kid)] = body.secret
        ACTIVE_INBOUND_KID_OVERRIDE[company] = body.kid
    return {"tenant": company, "kid": body.kid, "action": body.action}


@app.post("/mock/reset")
async def reset_simulator(items: list[SeedRecordItem] | None = None, db: AsyncSession = Depends(get_db)):
    if not settings.demo_mode_enabled:
        raise HTTPException(status_code=403, detail={"code": "FORBIDDEN", "message": "Reset disabled."})
    REVOKED_KIDS.clear()
    ACTIVE_INBOUND_KID_OVERRIDE.clear()
    _EXTRA_FAULTS.clear()
    await db.execute(delete(SimulatorNonce))
    await db.execute(delete(SimulatorIdempotencyKey))
    await db.execute(delete(SimulatorFaultConfig))
    if items is not None:
        await db.execute(delete(SimulatorProcessingRecord))
        for item in items:
            slug = (
                "reliance" if item.purpose_code.startswith(("JIO_", "RELIANCE_")) else
                "best" if item.purpose_code.startswith(("BEST_", "CHALO_")) else
                "tata"
            )
            db.add(
                SimulatorProcessingRecord(
                    tenant_slug=slug,
                    pairwise_subject_id=item.pairwise_subject_id,
                    purpose_code=item.purpose_code,
                    consent_id=item.consent_id,
                    state=item.state,
                    is_legal_hold=item.is_legal_hold,
                )
            )
    await db.commit()
    return {"status": "reset_ok", "is_simulated": True}
