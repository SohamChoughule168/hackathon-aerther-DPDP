"""Audit hash-chain, Ed25519 receipt signing, root anchoring, and verification service."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import (
    canonical_json_bytes,
    compute_audit_event_hash,
    sha256_hex,
    sign_ed25519_payload,
    verify_ed25519_payload,
)
from app.db.base import utc_now
from app.db.models import AuditEvent, AuditHashRoot, ConsentReceipt, User


async def append_audit_event(
    db: AsyncSession,
    *,
    settings: Settings,
    user_id: str,
    fiduciary_id: str | None,
    consent_id: str | None,
    correlation_id: str,
    actor_type: str,
    actor_id: str,
    action: str,
    prior_state: dict[str, Any] | None,
    new_state: dict[str, Any],
    notice_version_id: str | None,
    notice_snapshot_hash: str | None,
    webhook_status: str = "NOT_APPLICABLE",
    sharing_metadata: dict[str, Any] | None = None,
    issue_receipt_type: str | None = None,
    fiduciary_slug: str | None = None,
    purpose_code: str | None = None,
    processing_basis: str | None = None,
) -> tuple[AuditEvent, ConsentReceipt | None]:
    """Append an immutable per-user hash-chained audit event and optional Ed25519 receipt."""
    is_pg = bool(db.bind and db.bind.dialect.name == "postgresql")
    if is_pg:
        # Lock parent User row to serialize per-user chain_seq without needing UPDATE on append-only audit_events
        await db.execute(select(User.id).where(User.id == user_id).with_for_update())

    stmt = (
        select(AuditEvent)
        .where(AuditEvent.user_id == user_id)
        .order_by(AuditEvent.user_chain_seq.desc())
        .limit(1)
    )

    prev_event = (await db.execute(stmt)).scalar_one_or_none()
    seq = (prev_event.user_chain_seq + 1) if prev_event else 1
    prev_hash = prev_event.event_hash if prev_event else None
    now = utc_now()
    now_iso = now.isoformat()

    ev_hash = compute_audit_event_hash(
        user_id=user_id,
        user_chain_seq=seq,
        prev_event_hash=prev_hash,
        fiduciary_id=fiduciary_id,
        consent_id=consent_id,
        action=action,
        prior_state=prior_state,
        new_state=new_state,
        notice_version_id=notice_version_id,
        notice_snapshot_hash=notice_snapshot_hash,
        created_at_iso=now_iso,
    )
    ev_id = str(uuid.uuid4())
    ev = AuditEvent(
        id=ev_id,
        user_id=user_id,
        fiduciary_id=fiduciary_id,
        consent_id=consent_id,
        correlation_id=correlation_id,
        actor_type=actor_type,
        actor_id=actor_id,
        action=action,
        prior_state=prior_state,
        new_state=new_state,
        notice_version_id=notice_version_id,
        notice_snapshot_hash=notice_snapshot_hash,
        sharing_metadata=sharing_metadata,
        webhook_status=webhook_status,
        user_chain_seq=seq,
        prev_event_hash=prev_hash,
        event_hash=ev_hash,
        created_at=now,
    )
    db.add(ev)
    await db.flush()

    receipt: ConsentReceipt | None = None
    if issue_receipt_type and fiduciary_id:
        receipt_payload = {
            "receipt_version": "2.1.0",
            "audit_event_id": ev_id,
            "user_id": user_id,
            "fiduciary_slug": fiduciary_slug,
            "purpose_code": purpose_code,
            "action": action,
            "processing_basis": processing_basis,
            "notice_version_id": notice_version_id,
            "notice_snapshot_hash": notice_snapshot_hash,
            "event_hash": ev_hash,
            "issued_at": now_iso,
        }
        sig = sign_ed25519_payload(receipt_payload, settings.receipt_ed25519_private_key)
        anchor_mode = (
            "SIMULATED_LOCAL"
            if settings.audit_anchor_worm_uri.startswith("local://")
            else "ANCHORED_EXTERNAL"
        )
        receipt = ConsentReceipt(
            id=str(uuid.uuid4()),
            audit_event_id=ev_id,
            user_id=user_id,
            fiduciary_id=fiduciary_id,
            receipt_type=issue_receipt_type,
            payload_json=receipt_payload,
            payload_sha256=sha256_hex(canonical_json_bytes(receipt_payload)),
            signature_alg="Ed25519",
            key_id=settings.receipt_key_id,
            signature_b64=sig,
            anchor_status=anchor_mode,
            issued_at=now,
        )
        db.add(receipt)
        await db.flush()

    return ev, receipt


async def anchor_user_hash_root(
    db: AsyncSession,
    *,
    settings: Settings,
    user_id: str,
) -> AuditHashRoot | None:
    """Checkpoint the user's current audit chain head into audit_hash_roots."""
    events = (
        await db.execute(
            select(AuditEvent)
            .where(AuditEvent.user_id == user_id)
            .order_by(AuditEvent.user_chain_seq.asc())
        )
    ).scalars().all()
    if not events:
        return None
    latest = events[-1]
    now = utc_now()
    anchor_mode = (
        "SIMULATED_LOCAL"
        if settings.audit_anchor_worm_uri.startswith("local://")
        else "EXTERNAL_WORM"
    )
    payload = {
        "user_id": user_id,
        "root_scope": "PER_USER_CHECKPOINT",
        "from_chain_seq": events[0].user_chain_seq,
        "to_chain_seq": latest.user_chain_seq,
        "root_hash": latest.event_hash,
        "event_count": len(events),
        "anchor_uri": settings.audit_anchor_worm_uri,
        "anchored_at": now.isoformat(),
    }
    root = AuditHashRoot(
        id=str(uuid.uuid4()),
        user_id=user_id,
        root_scope="PER_USER_CHECKPOINT",
        from_chain_seq=events[0].user_chain_seq,
        to_chain_seq=latest.user_chain_seq,
        root_hash=latest.event_hash,
        event_count=len(events),
        key_id=settings.receipt_key_id,
        signature_b64=sign_ed25519_payload(payload, settings.receipt_ed25519_private_key),
        anchor_uri=settings.audit_anchor_worm_uri,
        anchor_mode=anchor_mode,
        anchored_at=now,
    )
    db.add(root)
    await db.flush()
    return root


async def verify_user_audit_chain(
    db: AsyncSession,
    *,
    settings: Settings,
    user_id: str,
) -> tuple[bool, list[AuditEvent], bool, AuditHashRoot | None]:
    """Recompute every SHA-256 link in user's audit chain and check latest signed root."""
    events = (
        await db.execute(
            select(AuditEvent)
            .where(AuditEvent.user_id == user_id)
            .order_by(AuditEvent.user_chain_seq.asc())
        )
    ).scalars().all()

    chain_valid = True
    expected_prev: str | None = None
    expected_seq = 1
    for ev in events:
        if ev.user_chain_seq != expected_seq or ev.prev_event_hash != expected_prev:
            chain_valid = False
            break
        created_dt: datetime = ev.created_at
        if created_dt.tzinfo is None:
            from datetime import timezone
            created_dt = created_dt.replace(tzinfo=timezone.utc)
        recomputed = compute_audit_event_hash(
            user_id=ev.user_id,
            user_chain_seq=ev.user_chain_seq,
            prev_event_hash=ev.prev_event_hash,
            fiduciary_id=ev.fiduciary_id,
            consent_id=ev.consent_id,
            action=ev.action,
            prior_state=ev.prior_state,
            new_state=ev.new_state,
            notice_version_id=ev.notice_version_id,
            notice_snapshot_hash=ev.notice_snapshot_hash,
            created_at_iso=created_dt.isoformat(),
        )
        if recomputed != ev.event_hash:
            chain_valid = False
            break
        expected_prev = ev.event_hash
        expected_seq += 1

    latest_root = (
        await db.execute(
            select(AuditHashRoot)
            .where(AuditHashRoot.user_id == user_id)
            .order_by(AuditHashRoot.to_chain_seq.desc(), AuditHashRoot.anchored_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    anchor_verified = False
    if latest_root and events:
        root_dt = latest_root.anchored_at
        if root_dt.tzinfo is None:
            from datetime import timezone
            root_dt = root_dt.replace(tzinfo=timezone.utc)
        root_payload = {
            "user_id": user_id,
            "root_scope": latest_root.root_scope,
            "from_chain_seq": latest_root.from_chain_seq,
            "to_chain_seq": latest_root.to_chain_seq,
            "root_hash": latest_root.root_hash,
            "event_count": latest_root.event_count,
            "anchor_uri": latest_root.anchor_uri,
            "anchored_at": root_dt.isoformat(),
        }
        sig_ok = verify_ed25519_payload(
            root_payload,
            latest_root.signature_b64,
            settings.receipt_ed25519_public_key,
        )
        seq_match = any(
            e.user_chain_seq == latest_root.to_chain_seq
            and e.event_hash == latest_root.root_hash
            for e in events
        )
        anchor_verified = bool(sig_ok and seq_match and chain_valid)

    return chain_valid, list(events), anchor_verified, latest_root
