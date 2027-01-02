"""Transactional outbox dispatcher, exponential backoff + jitter, ACK verifier, and key state checks."""
from __future__ import annotations

import hashlib
import hmac
import json
import random
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.resilience import get_telemetry, get_webhook_circuits
from app.core.security import (
    canonical_json_bytes,
    parse_webhook_signature_header,
    SecurityStore,
    sign_webhook_body,
)
from app.db.base import utc_now
from app.db.models import (
    AuditEvent,
    ConsentPurpose,
    Fiduciary,
    UserConsent,
    WebhookDelivery,
    WebhookKeyState,
)
from app.modules.audit.service import anchor_user_hash_root, append_audit_event
from app.schemas import FiduciaryAckPayload


_DEFAULT_HTTP_TRANSPORT: httpx.AsyncBaseTransport | None = None


def set_default_http_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    """Allow test harnesses to attach an in-process ASGI simulator transport cleanly."""
    global _DEFAULT_HTTP_TRANSPORT
    _DEFAULT_HTTP_TRANSPORT = transport


def compute_backoff_seconds(attempt_number: int) -> float:
    """Bounded exponential backoff with full jitter per ADR/Component Design."""
    base = min(30.0, 1.0 * (2 ** max(0, attempt_number - 1)))
    return round(base * random.uniform(0.75, 1.25), 2)


async def get_active_signing_key(
    db: AsyncSession, settings: Settings, fiduciary_slug: str, direction: str
) -> tuple[str, str]:
    """Return active (kid, secret) for the requested fiduciary and direction."""
    ring = settings.get_keyring(fiduciary_slug, direction)
    stmt = (
        select(WebhookKeyState)
        .where(
            WebhookKeyState.fiduciary_slug == fiduciary_slug,
            WebhookKeyState.direction == direction,
            WebhookKeyState.status == "ACTIVE",
        )
        .order_by(WebhookKeyState.activated_at.desc())
    )
    active_rows = (await db.execute(stmt)).scalars().all()
    for row in active_rows:
        if row.kid in ring:
            return row.kid, ring[row.kid]
        # Dynamic rotated kids stored in dev env use deterministic derived demo secret only in non-prod
        if settings.app_env.lower() in {"local", "dev", "test"} and ring:
            return row.kid, f"rotated-dev-secret-{row.kid}"
    if ring:
        first_kid = next(iter(ring))
        return first_kid, ring[first_kid]
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={
            "error_code": "WEBHOOK_KEY_UNAVAILABLE",
            "message": f"No active {direction} webhook key configured for {fiduciary_slug}.",
        },
    )


async def resolve_verification_key(
    db: AsyncSession, settings: Settings, fiduciary_slug: str, direction: str, kid: str
) -> str:
    """Verify key state (ACTIVE or RETIRED_GRACE allowed; REVOKED rejected with 401 KEY_REVOKED)."""
    key_row = (
        await db.execute(
            select(WebhookKeyState).where(
                WebhookKeyState.kid == kid,
                WebhookKeyState.fiduciary_slug == fiduciary_slug,
                WebhookKeyState.direction == direction,
            )
        )
    ).scalar_one_or_none()
    if key_row:
        if key_row.status == "REVOKED":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail={
                    "error_code": "KEY_REVOKED",
                    "message": f"Webhook key '{kid}' has been revoked.",
                },
            )
    ring = settings.get_keyring(fiduciary_slug, direction)
    if kid in ring:
        return ring[kid]
    if key_row and key_row.status in ("ACTIVE", "RETIRED_GRACE") and settings.app_env.lower() in {"local", "dev", "test"}:
        return f"rotated-dev-secret-{kid}"
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={
            "error_code": "UNKNOWN_WEBHOOK_KEY_ID",
            "message": f"Unrecognized {direction} key id '{kid}' for {fiduciary_slug}.",
        },
    )


async def apply_verified_ack(
    db: AsyncSession,
    *,
    settings: Settings,
    delivery: WebhookDelivery,
    ack: FiduciaryAckPayload,
) -> None:
    """Transition UserConsent, WebhookDelivery, AuditEvent hash chain, and Ed25519 receipt atomically."""
    if delivery.status == "ACKNOWLEDGED":
        return

    consent = await db.get(UserConsent, delivery.consent_id)
    purpose = await db.get(ConsentPurpose, consent.purpose_id) if consent else None
    fid = await db.get(Fiduciary, delivery.fiduciary_id)
    if not consent or not purpose or not fid:
        return

    prior_state = {
        "consent_status": consent.consent_status,
        "processing_status": consent.processing_status,
        "deletion_status": consent.deletion_status,
        "retention_status": consent.retention_status,
    }
    now = utc_now()
    delivery.status = "ACKNOWLEDGED"
    delivery.last_http_status = 200
    delivery.last_error_code = None
    delivery.ack_payload = json.loads(ack.model_dump_json())
    delivery.ack_received_at = now
    delivery.updated_at = now

    consent.webhook_delivery_status = "ACKNOWLEDGED"
    consent.updated_at = now

    receipt_type: str | None = None
    actions_to_log: list[str] = []

    if delivery.event_type == "consent.withdrawal":
        consent.consent_status = "WITHDRAWN"
        consent.processing_status = "STOPPED"
        if purpose.retention_constraint == "STATUTORY_RETENTION_HOLD":
            consent.deletion_status = "BLOCKED_BY_LEGAL_HOLD"
            consent.retention_status = "FIDUCIARY_LEGAL_HOLD"
        else:
            consent.deletion_status = "ELIGIBLE"
            consent.retention_status = "STATUTORY_AUDIT_7YR"
        actions_to_log = ["WITHDRAWAL_ACKNOWLEDGED", "PROCESSING_STOPPED"]
        receipt_type = "WITHDRAWAL_RECEIPT"
    elif delivery.event_type == "legitimate_use.non_consent":
        consent.consent_status = "NON_CONSENT_INDICATED"
        consent.processing_status = "STOPPED"
        if purpose.retention_constraint == "STATUTORY_RETENTION_HOLD":
            consent.deletion_status = "BLOCKED_BY_LEGAL_HOLD"
            consent.retention_status = "FIDUCIARY_LEGAL_HOLD"
        else:
            consent.deletion_status = "ELIGIBLE"
            consent.retention_status = "STATUTORY_AUDIT_7YR"
        actions_to_log = ["SEC7A_CESSATION_ACKNOWLEDGED", "PROCESSING_STOPPED"]
        receipt_type = "NON_CONSENT_RECEIPT"
    elif delivery.event_type == "consent.granted":
        consent.consent_status = "GRANTED"
        consent.processing_status = "ACTIVE"
        actions_to_log = ["CONSENT_ACKNOWLEDGED"]
        receipt_type = "GRANT_RECEIPT"
    elif delivery.event_type == "deletion.requested":
        if ack.event_type == "deletion.blocked_legal_hold":
            consent.deletion_status = "BLOCKED_BY_LEGAL_HOLD"
            consent.retention_status = "FIDUCIARY_LEGAL_HOLD"
            actions_to_log = ["DELETION_BLOCKED_BY_LEGAL_HOLD"]
            receipt_type = "LEGAL_HOLD_NOTICE"
        else:
            consent.deletion_status = "SIMULATED_DELETED"
            consent.processing_status = "STOPPED"
            actions_to_log = ["DELETION_ACKNOWLEDGED", "SIMULATED_DELETED"]
            receipt_type = "DELETION_RECEIPT"

    await db.flush()
    new_state = {
        "consent_status": consent.consent_status,
        "processing_status": consent.processing_status,
        "deletion_status": consent.deletion_status,
        "retention_status": consent.retention_status,
        "simulator_tx_ref": ack.simulator_tx_ref,
        "is_simulated": True,
    }
    for idx, act in enumerate(actions_to_log):
        is_last = idx == len(actions_to_log) - 1
        existing_act = (
            await db.execute(
                select(AuditEvent).where(
                    AuditEvent.correlation_id == delivery.correlation_id,
                    AuditEvent.action == act,
                )
            )
        ).scalar_one_or_none()
        if existing_act:
            continue
        await append_audit_event(
            db,
            settings=settings,
            user_id=consent.user_id,
            fiduciary_id=fid.id,
            consent_id=consent.id,
            correlation_id=delivery.correlation_id,
            actor_type="FIDUCIARY_SIMULATOR",
            actor_id=f"{fid.slug}-simulator",
            action=act,
            prior_state=prior_state,
            new_state=new_state,
            notice_version_id=consent.notice_version_id,
            notice_snapshot_hash=consent.notice_snapshot_hash,
            webhook_status="ACKNOWLEDGED",
            issue_receipt_type=receipt_type if is_last else None,
            fiduciary_slug=fid.slug,
            purpose_code=purpose.purpose_code,
            processing_basis=purpose.processing_basis,
        )


async def _send_claimed_delivery(
    db: AsyncSession,
    *,
    delivery: WebhookDelivery,
    fid: Fiduciary,
    consent: UserConsent,
    kid: str,
    secret: str,
    settings: Settings,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> WebhookDelivery | None:
    delivery_id = delivery.id
    circuits = get_webhook_circuits()
    circuits.sync_limits(
        threshold=settings.webhook_circuit_threshold,
        cooldown_seconds=settings.webhook_circuit_cooldown_seconds,
        concurrency_limit=settings.webhook_concurrency_per_fiduciary,
    )
    breaker = circuits.get_breaker(
        fid.slug,
        threshold=settings.webhook_circuit_threshold,
        cooldown_seconds=settings.webhook_circuit_cooldown_seconds,
    )
    semaphore = circuits.get_semaphore(fid.slug, settings.webhook_concurrency_per_fiduciary)
    telemetry = get_telemetry()

    payload_bytes = canonical_json_bytes(delivery.request_payload)
    sig_header, _ts = sign_webhook_body(secret, kid, payload_bytes)
    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Key-Id": kid,
        "X-Webhook-Signature": sig_header,
        "X-Webhook-Id": delivery.nonce,
        "Idempotency-Key": delivery.idempotency_key,
        "X-Correlation-ID": delivery.correlation_id,
        "X-Sync-Ack-Handled": "true",
    }

    target_url = delivery.target_url
    if target_url.startswith("http://fiduciary-simulator:8001") and (
        "127.0.0.1" in settings.fiduciary_simulator_base_url
        or "localhost" in settings.fiduciary_simulator_base_url
    ):
        target_url = target_url.replace(
            "http://fiduciary-simulator:8001",
            settings.fiduciary_simulator_base_url.rstrip("/"),
        )

    eff_transport = http_transport or _DEFAULT_HTTP_TRANSPORT
    timeout_cfg = httpx.Timeout(
        connect=max(0.5, float(settings.webhook_connect_timeout_seconds)),
        read=max(0.5, float(settings.webhook_read_timeout_seconds)),
        write=5.0,
        pool=2.0,
    )
    client_kwargs: dict[str, Any] = {"timeout": timeout_cfg, "follow_redirects": False}
    if eff_transport is not None:
        client_kwargs["transport"] = eff_transport

    t0 = time.perf_counter()
    try:
        async with semaphore:
            async with httpx.AsyncClient(**client_kwargs) as client:
                resp = await client.post(target_url, content=payload_bytes, headers=headers)
    except Exception as exc:
        dur_ms = (time.perf_counter() - t0) * 1000.0
        breaker.record_failure()
        await _record_retry_or_dlq(
            db,
            delivery_id=delivery_id,
            http_status=None,
            error_code=f"TRANSPORT_{type(exc).__name__}",
            settings=settings,
            latency_ms=dur_ms,
        )
        return await db.get(WebhookDelivery, delivery_id)

    dur_ms = (time.perf_counter() - t0) * 1000.0
    if resp.status_code == 200:
        ack_kid = resp.headers.get("x-webhook-key-id") or ""
        ack_sig = resp.headers.get("x-webhook-signature") or ""
        try:
            ts_val, sig_kid, v1_hex = parse_webhook_signature_header(ack_sig)
            effective_kid = sig_kid or ack_kid
            in_secret = await resolve_verification_key(
                db, settings, fid.slug, "INBOUND", effective_kid
            )
            expected = hmac.new(
                in_secret.encode("utf-8"),
                f"{ts_val}.".encode("utf-8") + resp.content,
                hashlib.sha256,
            ).hexdigest()
            if not hmac.compare_digest(expected, v1_hex):
                raise ValueError("BAD_INBOUND_ACK_SIGNATURE")
            ack_obj = FiduciaryAckPayload.model_validate_json(resp.content)
        except HTTPException as hex_exc:
            err_code = (
                hex_exc.detail.get("error_code", "INBOUND_ACK_REJECTED")
                if isinstance(hex_exc.detail, dict)
                else "INBOUND_ACK_REJECTED"
            )
            await _record_retry_or_dlq(
                db,
                delivery_id=delivery_id,
                http_status=401,
                error_code=err_code,
                settings=settings,
                latency_ms=dur_ms,
            )
            return await db.get(WebhookDelivery, delivery_id)
        except Exception:
            await _record_retry_or_dlq(
                db,
                delivery_id=delivery_id,
                http_status=401,
                error_code="INVALID_ACK_SIGNATURE",
                settings=settings,
                latency_ms=dur_ms,
            )
            return await db.get(WebhookDelivery, delivery_id)

        breaker.record_success()
        fresh_del = await db.get(WebhookDelivery, delivery_id)
        if fresh_del:
            await apply_verified_ack(db, settings=settings, delivery=fresh_del, ack=ack_obj)
            await db.commit()
            telemetry.record_webhook_result(
                outcome="ACK",
                fiduciary_slug=fid.slug,
                latency_ms=dur_ms,
                correlation_id=fresh_del.correlation_id,
            )
            try:
                await anchor_user_hash_root(db, settings=settings, user_id=consent.user_id)
                await db.commit()
            except Exception:
                # External/checkpoint failure must never roll back a committed consent ACK
                await db.rollback()
        return fresh_del

    if resp.status_code == 429 or resp.status_code >= 500 or resp.status_code == 408:
        breaker.record_failure()
    retry_after_s: int | None = None
    if resp.status_code == 429:
        ra_raw = resp.headers.get("retry-after", "")
        if ra_raw.isdigit():
            retry_after_s = max(1, min(int(ra_raw), 60))

    await _record_retry_or_dlq(
        db,
        delivery_id=delivery_id,
        http_status=resp.status_code,
        error_code=f"HTTP_{resp.status_code}",
        settings=settings,
        latency_ms=dur_ms,
        retry_after_seconds=retry_after_s,
    )
    return await db.get(WebhookDelivery, delivery_id)


async def reclaim_stale_dispatched_deliveries(
    db: AsyncSession,
    *,
    settings: Settings,
) -> int:
    """Recover DISPATCHED deliveries whose worker lease expired cleanly without silent drop."""
    now = utc_now()
    lease_s = max(5, int(settings.webhook_dispatch_lease_seconds))
    cutoff = now - timedelta(seconds=lease_s)
    stmt = select(WebhookDelivery).where(
        WebhookDelivery.status == "DISPATCHED",
        WebhookDelivery.updated_at <= cutoff,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    stale_rows = (await db.execute(stmt)).scalars().all()
    recovered = 0
    telemetry = get_telemetry()
    for row in stale_rows:
        fid = await db.get(Fiduciary, row.fiduciary_id)
        consent = await db.get(UserConsent, row.consent_id)
        slug = fid.slug if fid else "unknown"
        if row.attempt_count >= row.max_attempts:
            row.status = "FAILED_DLQ"
            row.last_error_code = "STALE_LEASE_EXHAUSTED"
            row.updated_at = now
            if consent:
                consent.webhook_delivery_status = "FAILED_DLQ"
                await append_audit_event(
                    db,
                    settings=settings,
                    user_id=consent.user_id,
                    fiduciary_id=row.fiduciary_id,
                    consent_id=consent.id,
                    correlation_id=row.correlation_id,
                    actor_type="SYSTEM",
                    actor_id="outbox-worker",
                    action="WEBHOOK_FAILED_DLQ",
                    prior_state={"webhook_delivery_status": "DISPATCHED"},
                    new_state={
                        "webhook_delivery_status": "FAILED_DLQ",
                        "error_code": "STALE_LEASE_EXHAUSTED",
                        "attempts": row.attempt_count,
                    },
                    notice_version_id=consent.notice_version_id,
                    notice_snapshot_hash=consent.notice_snapshot_hash,
                    webhook_status="FAILED_DLQ",
                    fiduciary_slug=slug,
                )
            telemetry.record_webhook_result(
                outcome="DLQ",
                fiduciary_slug=slug,
                error_code="STALE_LEASE_EXHAUSTED",
                correlation_id=row.correlation_id,
            )
        else:
            row.status = "RETRYING"
            row.last_error_code = "STALE_DISPATCH_LEASE_RECOVERED"
            row.next_retry_at = now
            row.updated_at = now
            if consent:
                consent.webhook_delivery_status = "RETRYING"
            telemetry.record_webhook_result(
                outcome="LEASE_RECOVERED",
                fiduciary_slug=slug,
                error_code="STALE_DISPATCH_LEASE_RECOVERED",
                correlation_id=row.correlation_id,
            )
        recovered += 1
    return recovered


async def dispatch_single_delivery(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    delivery_id: str,
    settings: Settings,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> WebhookDelivery | None:
    """Atomically claim and dispatch one WebhookDelivery, using FOR UPDATE SKIP LOCKED on PostgreSQL."""
    async with session_factory() as db:
        stmt = select(WebhookDelivery).where(
            WebhookDelivery.id == delivery_id,
            WebhookDelivery.status.in_(["PENDING", "RETRYING"]),
        )
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)

        delivery = (await db.execute(stmt)).scalar_one_or_none()
        if not delivery:
            return await db.get(WebhookDelivery, delivery_id)
        fid = await db.get(Fiduciary, delivery.fiduciary_id)
        consent = await db.get(UserConsent, delivery.consent_id)
        if not fid or not consent:
            return delivery

        try:
            kid, secret = await get_active_signing_key(db, settings, fid.slug, "OUTBOUND")
            pinned = (
                await db.execute(
                    select(WebhookKeyState).where(WebhookKeyState.kid == delivery.key_id)
                )
            ).scalar_one_or_none()
            if pinned and pinned.status == "REVOKED":
                delivery.key_id = kid
        except HTTPException:
            delivery.status = "FAILED_DLQ"
            delivery.last_error_code = "OUTBOUND_KEY_PAUSED_OR_REVOKED"
            await db.commit()
            return delivery

        delivery.attempt_count += 1
        delivery.status = "DISPATCHED"
        delivery.nonce = str(uuid.uuid4())
        delivery.key_id = kid
        delivery.updated_at = utc_now()
        consent.webhook_delivery_status = "DISPATCHED"
        await db.commit()

        return await _send_claimed_delivery(
            db,
            delivery=delivery,
            fid=fid,
            consent=consent,
            kid=kid,
            secret=secret,
            settings=settings,
            http_transport=http_transport,
        )


async def claim_due_deliveries(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    settings: Settings,
    batch_size: int = 10,
) -> list[tuple[str, str, str]]:
    """Recover stale leases, skip OPEN fiduciary circuits cleanly, and claim due outbox rows."""
    circuits = get_webhook_circuits()
    circuits.sync_limits(
        threshold=settings.webhook_circuit_threshold,
        cooldown_seconds=settings.webhook_circuit_cooldown_seconds,
        concurrency_limit=settings.webhook_concurrency_per_fiduciary,
    )
    claimed_items: list[tuple[str, str, str]] = []
    async with session_factory() as db:
        await reclaim_stale_dispatched_deliveries(db, settings=settings)

        now = utc_now()
        stmt = (
            select(WebhookDelivery)
            .where(
                WebhookDelivery.status.in_(["PENDING", "RETRYING"]),
                WebhookDelivery.next_retry_at <= now,
            )
            .order_by(WebhookDelivery.next_retry_at.asc(), WebhookDelivery.created_at.asc())
            .limit(batch_size)
        )
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)

        rows = (await db.execute(stmt)).scalars().all()
        for delivery in rows:
            fid = await db.get(Fiduciary, delivery.fiduciary_id)
            consent = await db.get(UserConsent, delivery.consent_id)
            if not fid or not consent:
                continue
            breaker = circuits.get_breaker(
                fid.slug,
                threshold=settings.webhook_circuit_threshold,
                cooldown_seconds=settings.webhook_circuit_cooldown_seconds,
            )
            if not breaker.allow_request():
                # Defer cleanly without burning attempt_count when fiduciary circuit is OPEN
                cooldown_wait = max(1.0, breaker.cooldown_remaining_seconds() or 5.0)
                delivery.status = "RETRYING"
                delivery.last_error_code = "SIMULATOR_CIRCUIT_OPEN"
                delivery.next_retry_at = now + timedelta(seconds=cooldown_wait)
                delivery.updated_at = now
                continue
            try:
                kid, secret = await get_active_signing_key(db, settings, fid.slug, "OUTBOUND")
            except HTTPException:
                delivery.status = "FAILED_DLQ"
                delivery.last_error_code = "OUTBOUND_KEY_PAUSED_OR_REVOKED"
                continue
            delivery.attempt_count += 1
            delivery.status = "DISPATCHED"
            delivery.nonce = str(uuid.uuid4())
            delivery.key_id = kid
            delivery.updated_at = now
            consent.webhook_delivery_status = "DISPATCHED"
            claimed_items.append((delivery.id, kid, secret))
        await db.commit()
    return claimed_items


async def run_outbox_cycle(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    settings: Settings,
    batch_size: int = 10,
    http_transport: httpx.AsyncBaseTransport | None = None,
) -> int:
    """Claim due rows with SKIP LOCKED and dispatch outside the row lock."""
    claimed = await claim_due_deliveries(
        session_factory, settings=settings, batch_size=batch_size
    )
    processed = 0
    for delivery_id, kid, secret in claimed:
        async with session_factory() as db:
            delivery = await db.get(WebhookDelivery, delivery_id)
            if not delivery:
                continue
            fid = await db.get(Fiduciary, delivery.fiduciary_id)
            consent = await db.get(UserConsent, delivery.consent_id)
            if not fid or not consent:
                continue
            await _send_claimed_delivery(
                db,
                delivery=delivery,
                fid=fid,
                consent=consent,
                kid=kid,
                secret=secret,
                settings=settings,
                http_transport=http_transport,
            )
            processed += 1
    return processed


async def _record_retry_or_dlq(
    db: AsyncSession,
    *,
    delivery_id: str,
    http_status: int | None,
    error_code: str,
    settings: Settings,
    latency_ms: float | None = None,
    retry_after_seconds: int | None = None,
) -> None:
    delivery = await db.get(WebhookDelivery, delivery_id)
    if not delivery or delivery.status == "ACKNOWLEDGED":
        return
    consent = await db.get(UserConsent, delivery.consent_id)
    fid = await db.get(Fiduciary, delivery.fiduciary_id)
    slug = fid.slug if fid else "unknown"
    now = utc_now()
    telemetry = get_telemetry()

    is_permanent = http_status in (400, 401, 403, 404, 422) or delivery.attempt_count >= delivery.max_attempts
    delivery.last_http_status = http_status
    delivery.last_error_code = error_code
    delivery.updated_at = now

    if is_permanent:
        delivery.status = "FAILED_DLQ"
        if consent:
            consent.webhook_delivery_status = "FAILED_DLQ"
            await append_audit_event(
                db,
                settings=settings,
                user_id=consent.user_id,
                fiduciary_id=delivery.fiduciary_id,
                consent_id=consent.id,
                correlation_id=delivery.correlation_id,
                actor_type="SYSTEM",
                actor_id="outbox-worker",
                action="WEBHOOK_FAILED_DLQ",
                prior_state={"webhook_delivery_status": "RETRYING"},
                new_state={
                    "webhook_delivery_status": "FAILED_DLQ",
                    "error_code": error_code,
                    "attempts": delivery.attempt_count,
                },
                notice_version_id=consent.notice_version_id,
                notice_snapshot_hash=consent.notice_snapshot_hash,
                webhook_status="FAILED_DLQ",
                fiduciary_slug=slug,
            )
        telemetry.record_webhook_result(
            outcome="DLQ",
            fiduciary_slug=slug,
            latency_ms=latency_ms,
            error_code=error_code,
            correlation_id=delivery.correlation_id,
        )
    else:
        backoff = max(
            compute_backoff_seconds(delivery.attempt_count),
            float(retry_after_seconds or 0),
        )
        delivery.status = "RETRYING"
        delivery.next_retry_at = now + timedelta(seconds=backoff)
        if consent:
            consent.webhook_delivery_status = "RETRYING"
        telemetry.record_webhook_result(
            outcome="RETRY",
            fiduciary_slug=slug,
            latency_ms=latency_ms,
            error_code=error_code,
            correlation_id=delivery.correlation_id,
        )
    await db.commit()


async def verify_inbound_ack_request(
    *,
    db: AsyncSession,
    settings: Settings,
    sec_store: SecurityStore,
    raw_body: bytes,
    x_webhook_key_id: str | None,
    x_webhook_signature: str | None,
    x_webhook_id: str | None,
    idempotency_key: str | None,
) -> FiduciaryAckPayload:
    if not x_webhook_signature or not x_webhook_id or not idempotency_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "MISSING_WEBHOOK_AUTH_HEADERS",
                "message": "X-Webhook-Signature, X-Webhook-Id, and Idempotency-Key required.",
            },
        )
    try:
        ts_val, sig_kid, v1_hex = parse_webhook_signature_header(x_webhook_signature)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error_code": "MALFORMED_SIGNATURE_HEADER", "message": str(exc)},
        ) from exc

    now_ts = int(datetime.now(timezone.utc).timestamp())
    if abs(now_ts - ts_val) > settings.webhook_timestamp_tolerance_seconds:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "WEBHOOK_TIMESTAMP_EXPIRED",
                "message": "Webhook timestamp outside allowed ±300s window.",
            },
        )

    ack = FiduciaryAckPayload.model_validate_json(raw_body)
    effective_kid = sig_kid or x_webhook_key_id or ack.key_id
    secret = await resolve_verification_key(
        db, settings, ack.fiduciary_slug, "INBOUND", effective_kid
    )
    expected = hmac.new(
        secret.encode("utf-8"),
        f"{ts_val}.".encode("utf-8") + raw_body,
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected, v1_hex):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "INVALID_HMAC_SIGNATURE",
                "message": "Inbound fiduciary ACK HMAC signature failed verification.",
            },
        )

    # Replay check via Redis/MemoryStore
    fresh_nonce = await sec_store.claim_replay_nonce(
        f"ack:{ack.fiduciary_slug}", x_webhook_id, ttl_seconds=300
    )
    if not fresh_nonce:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_code": "WEBHOOK_REPLAY_DETECTED",
                "message": "Duplicate inbound X-Webhook-Id nonce rejected.",
            },
        )
    return ack
