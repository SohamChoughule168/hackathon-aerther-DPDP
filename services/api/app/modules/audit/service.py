"""Audit hash-chain, domain-separated Merkle checkpoints, Ed25519 receipts, and async WORM anchoring."""
from __future__ import annotations

import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.logging import configure_logging, sanitize_log_text
from app.core.resilience import get_anchor_circuit, get_telemetry
from app.core.security import (
    canonical_json_bytes,
    compute_audit_event_hash,
    sha256_hex,
    sign_ed25519_payload,
    verify_ed25519_payload,
)
from app.db.base import utc_now
from app.db.models import (
    AuditAnchorDelivery,
    AuditChainState,
    AuditCheckpointLeaf,
    AuditEvent,
    AuditHashRoot,
    ConsentReceipt,
    User,
)
from app.modules.audit.anchor_provider import (
    AnchorDeliveryState,
    AuditAnchorConfigurationError,
    AuditAnchorError,
    AuditAnchorProvider,
    AuditAnchorVerificationError,
    build_anchor_provider,
    build_deterministic_object_key,
    canonical_external_envelope_bytes,
)
from app.modules.audit.merkle import (
    GENESIS_CHECKPOINT_HASH,
    MERKLE_VERSION,
    assert_manifest_pii_free,
    build_checkpoint_manifest,
    build_merkle_tree,
    compute_manifest_sha256,
    compute_merkle_leaf_hash,
    generate_inclusion_proof,
    verify_inclusion_proof,
)
from app.modules.audit.signer import (
    AuditManifestSigner,
    build_default_signer,
    ensure_signing_keys_seeded,
    get_all_public_key_map,
)


logger = configure_logging()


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
        # Lock parent User row with FOR NO KEY UPDATE to serialize per-user chain_seq without blocking FK FOR KEY SHARE on child inserts
        await db.execute(
            select(User.id).where(User.id == user_id).with_for_update(key_share=True)
        )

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
            if settings.audit_anchor_provider == "local_simulated"
            else "EXTERNAL_WORM_PENDING"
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


async def _get_or_create_chain_state(db: AsyncSession) -> AuditChainState:
    is_pg = bool(db.bind and db.bind.dialect.name == "postgresql")
    stmt = select(AuditChainState).where(AuditChainState.id == "global")
    if is_pg:
        stmt = stmt.with_for_update()
    state = (await db.execute(stmt)).scalar_one_or_none()
    if state is None:
        state = AuditChainState(
            id="global",
            last_checkpoint_seq=0,
            last_checkpoint_hash=GENESIS_CHECKPOINT_HASH,
            last_global_seq=0,
            updated_at=utc_now(),
        )
        db.add(state)
        await db.flush()
    return state


async def seal_global_merkle_checkpoint(
    db: AsyncSession,
    *,
    settings: Settings,
    signer: AuditManifestSigner | None = None,
    provider: AuditAnchorProvider | None = None,
    max_events: int = 500,
) -> tuple[AuditHashRoot, AuditAnchorDelivery] | None:
    """Seal all un-checkpointed audit events into a domain-separated, signed global Merkle checkpoint."""
    active_signer = signer or build_default_signer(settings)
    await ensure_signing_keys_seeded(db, settings, active_signer)

    chain_state = await _get_or_create_chain_state(db)
    already_anchored_subq = select(AuditCheckpointLeaf.audit_event_id)
    pending_events = (
        await db.execute(
            select(AuditEvent)
            .where(~AuditEvent.id.in_(already_anchored_subq))
            .order_by(AuditEvent.created_at.asc(), AuditEvent.id.asc())
            .limit(max_events)
        )
    ).scalars().all()
    if not pending_events:
        return None

    checkpoint_seq = chain_state.last_checkpoint_seq + 1
    checkpoint_id = str(uuid.uuid4())
    from_gseq = chain_state.last_global_seq + 1
    to_gseq = chain_state.last_global_seq + len(pending_events)
    now = utc_now()
    now_iso = now.isoformat()

    leaf_hashes: list[str] = []
    leaf_rows: list[AuditCheckpointLeaf] = []
    for idx, ev in enumerate(pending_events):
        gseq = from_gseq + idx
        lh = compute_merkle_leaf_hash(
            user_id=ev.user_id,
            user_chain_seq=ev.user_chain_seq,
            global_seq=gseq,
            event_hash=ev.event_hash,
        )
        leaf_hashes.append(lh)
        leaf_rows.append(
            AuditCheckpointLeaf(
                id=str(uuid.uuid4()),
                root_id=checkpoint_id,
                audit_event_id=ev.id,
                user_id=ev.user_id,
                user_chain_seq=ev.user_chain_seq,
                global_seq=gseq,
                leaf_index=idx,
                leaf_hash=lh,
                created_at=now,
            )
        )

    merkle_root, _levels = build_merkle_tree(leaf_hashes)
    provider_obj = provider or build_anchor_provider(settings)
    object_key = build_deterministic_object_key(
        prefix=settings.audit_anchor_gcs_prefix,
        environment=settings.app_env,
        checkpoint_seq=checkpoint_seq,
        checkpoint_id=checkpoint_id,
    )
    prev_cp_hash = chain_state.last_checkpoint_hash or GENESIS_CHECKPOINT_HASH
    manifest = build_checkpoint_manifest(
        checkpoint_id=checkpoint_id,
        checkpoint_seq=checkpoint_seq,
        merkle_root=merkle_root,
        covered_event_count=len(pending_events),
        from_global_seq=from_gseq,
        to_global_seq=to_gseq,
        previous_checkpoint_hash=prev_cp_hash,
        created_at_iso=now_iso,
        key_id=active_signer.key_id,
        environment=settings.app_env,
        provider_name=provider_obj.provider_name,
    )
    assert_manifest_pii_free(manifest, object_key=object_key)
    manifest_sha = compute_manifest_sha256(manifest)
    signature_b64 = active_signer.sign_manifest(manifest)

    if provider_obj.provider_name == "local_simulated":
        envelope_bytes = canonical_external_envelope_bytes(
            manifest=manifest, manifest_sha256=manifest_sha, signature_b64=signature_b64
        )
        sub, _ver = await provider_obj.submit_and_verify(
            checkpoint_seq=checkpoint_seq,
            checkpoint_id=checkpoint_id,
            payload_bytes=envelope_bytes,
            manifest=manifest,
        )
        initial_status: AnchorDeliveryState = "SIMULATED_LOCAL"
        anchor_uri = sub.anchor_uri
        bucket_name = None
        obj_gen = sub.object_generation
        obj_metagen = sub.object_metageneration
        retention_mode = sub.retention_mode
        retention_exp = None
        provider_meta = sub.provider_metadata
        verified_at = None
        attempts = 1
    else:
        initial_status = "EXTERNAL_WORM_PENDING"
        bucket_name = settings.audit_anchor_gcs_bucket or None
        anchor_uri = (
            f"gs://{bucket_name}/{object_key}"
            if bucket_name
            else f"gcs-unconfigured://{object_key}"
        )
        obj_gen = None
        obj_metagen = None
        retention_mode = "PENDING_VERIFICATION"
        retention_exp = None
        provider_meta = {"region": settings.audit_anchor_gcs_region}
        verified_at = None
        attempts = 0

    root_row = AuditHashRoot(
        id=checkpoint_id,
        user_id=None,
        root_scope="GLOBAL_MERKLE",
        from_chain_seq=from_gseq,
        to_chain_seq=to_gseq,
        from_global_seq=from_gseq,
        to_global_seq=to_gseq,
        checkpoint_seq=checkpoint_seq,
        prev_checkpoint_hash=prev_cp_hash,
        manifest_sha256=manifest_sha,
        merkle_construction_version=MERKLE_VERSION,
        manifest_json=manifest,
        root_hash=merkle_root,
        event_count=len(pending_events),
        key_id=active_signer.key_id,
        signature_b64=signature_b64,
        anchor_uri=anchor_uri,
        anchor_mode=initial_status,
        retention_mode=retention_mode,
        retention_expires_at=retention_exp,
        anchored_at=now,
    )
    db.add(root_row)
    await db.flush()

    for leaf in leaf_rows:
        db.add(leaf)

    delivery = AuditAnchorDelivery(
        id=str(uuid.uuid4()),
        root_id=checkpoint_id,
        checkpoint_seq=checkpoint_seq,
        provider_name=provider_obj.provider_name,
        status=initial_status,
        bucket_name=bucket_name,
        object_key=object_key,
        object_generation=obj_gen,
        object_metageneration=obj_metagen,
        retention_mode=retention_mode,
        retention_expires_at=retention_exp,
        attempt_count=attempts,
        max_attempts=settings.audit_anchor_max_retries,
        next_retry_at=now,
        last_http_status=200 if initial_status == "SIMULATED_LOCAL" else None,
        provider_metadata=provider_meta,
        verified_at=verified_at,
        created_at=now,
        updated_at=now,
    )
    db.add(delivery)

    chain_state.last_checkpoint_seq = checkpoint_seq
    chain_state.last_checkpoint_hash = manifest_sha
    chain_state.last_global_seq = to_gseq
    chain_state.updated_at = now
    await db.flush()
    return root_row, delivery


async def anchor_user_hash_root(
    db: AsyncSession,
    *,
    settings: Settings,
    user_id: str,
) -> AuditHashRoot | None:
    """Seal pending events into the global Merkle checkpoint without failing core consent transactions."""
    res = await seal_global_merkle_checkpoint(db, settings=settings)
    if res is not None:
        return res[0]
    latest_leaf = (
        await db.execute(
            select(AuditCheckpointLeaf)
            .where(AuditCheckpointLeaf.user_id == user_id)
            .order_by(AuditCheckpointLeaf.global_seq.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if latest_leaf:
        return await db.get(AuditHashRoot, latest_leaf.root_id)
    return (
        await db.execute(
            select(AuditHashRoot)
            .where(AuditHashRoot.user_id == user_id)
            .order_by(AuditHashRoot.to_chain_seq.desc(), AuditHashRoot.anchored_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


def compute_anchor_backoff_seconds(attempt_count: int) -> float:
    base = min(60.0, 2.0 * (2 ** max(0, attempt_count - 1)))
    return round(base * random.uniform(0.75, 1.25), 2)


async def reclaim_stale_anchor_deliveries(
    db: AsyncSession,
    *,
    settings: Settings,
) -> int:
    """Recover EXTERNAL_WORM_CLAIMED anchor jobs whose worker lease expired safely."""
    now = utc_now()
    lease_s = max(10, int(settings.audit_anchor_lease_seconds))
    cutoff = now - timedelta(seconds=lease_s)
    stmt = select(AuditAnchorDelivery).where(
        AuditAnchorDelivery.status == "EXTERNAL_WORM_CLAIMED",
        AuditAnchorDelivery.updated_at <= cutoff,
    )
    if db.bind and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    stale_rows = (await db.execute(stmt)).scalars().all()
    recovered = 0
    telemetry = get_telemetry()
    for row in stale_rows:
        if row.attempt_count >= row.max_attempts:
            row.status = "ANCHOR_FAILED"
            row.last_error_code = "STALE_ANCHOR_LEASE_EXHAUSTED"
            row.last_error_message = "Anchor worker claim timed out at max_attempts."
            telemetry.record_anchor_result(
                outcome="FAILED",
                checkpoint_seq=row.checkpoint_seq,
                error_code="STALE_ANCHOR_LEASE_EXHAUSTED",
            )
        else:
            row.status = "EXTERNAL_WORM_PENDING"
            row.next_retry_at = now
            row.last_error_code = "STALE_ANCHOR_LEASE_RECOVERED"
            telemetry.record_anchor_result(
                outcome="LEASE_RECOVERED",
                checkpoint_seq=row.checkpoint_seq,
                error_code="STALE_ANCHOR_LEASE_RECOVERED",
            )
        row.updated_at = now
        recovered += 1
    return recovered


async def process_single_anchor_delivery(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    delivery_id: str,
    settings: Settings,
    provider: AuditAnchorProvider | None = None,
) -> AuditAnchorDelivery | None:
    """Claim one pending/failed external anchor delivery via SKIP LOCKED and execute upload + read-back."""
    anchor_circuit = get_anchor_circuit()
    anchor_circuit.threshold = max(1, int(settings.audit_anchor_circuit_threshold))
    anchor_circuit.cooldown_seconds = max(1.0, float(settings.audit_anchor_circuit_cooldown_seconds))
    telemetry = get_telemetry()

    async with session_factory() as db:
        stmt = select(AuditAnchorDelivery).where(
            AuditAnchorDelivery.id == delivery_id,
            AuditAnchorDelivery.status == "EXTERNAL_WORM_PENDING",
        )
        if db.bind and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)

        delivery = (await db.execute(stmt)).scalar_one_or_none()
        if not delivery:
            return await db.get(AuditAnchorDelivery, delivery_id)

        root = await db.get(AuditHashRoot, delivery.root_id)
        if not root or not root.manifest_json or not root.manifest_sha256:
            return delivery

        delivery.status = "EXTERNAL_WORM_CLAIMED"
        delivery.attempt_count += 1
        delivery.updated_at = utc_now()
        manifest = dict(root.manifest_json)
        manifest_sha = root.manifest_sha256
        sig_b64 = root.signature_b64
        await db.commit()

    prov = provider or build_anchor_provider(settings)
    if prov.provider_name == "local_simulated":
        envelope_bytes = canonical_external_envelope_bytes(
            manifest=manifest, manifest_sha256=manifest_sha, signature_b64=sig_b64
        )
        sub, _ = await prov.submit_and_verify(
            checkpoint_seq=int(manifest["checkpoint_seq"]),
            checkpoint_id=str(manifest["checkpoint_id"]),
            payload_bytes=envelope_bytes,
            manifest=manifest,
        )
        async with session_factory() as db:
            d = await db.get(AuditAnchorDelivery, delivery_id)
            if d:
                d.status = "SIMULATED_LOCAL"
                d.object_generation = sub.object_generation
                d.retention_mode = sub.retention_mode
                d.provider_metadata = sub.provider_metadata
                d.last_http_status = 200
                d.last_error_code = None
                d.last_error_message = None
                d.updated_at = utc_now()
                await db.commit()
            return d

    envelope_bytes = canonical_external_envelope_bytes(
        manifest=manifest, manifest_sha256=manifest_sha, signature_b64=sig_b64
    )
    try:
        sub, ver = await prov.submit_and_verify(
            checkpoint_seq=int(manifest["checkpoint_seq"]),
            checkpoint_id=str(manifest["checkpoint_id"]),
            payload_bytes=envelope_bytes,
            manifest=manifest,
        )
        anchor_circuit.record_success()
        now = utc_now()
        async with session_factory() as db:
            d = await db.get(AuditAnchorDelivery, delivery_id)
            if d:
                d.status = sub.status
                d.bucket_name = sub.bucket_name
                d.object_key = sub.object_key
                d.object_generation = sub.object_generation
                d.object_metageneration = sub.object_metageneration
                d.retention_mode = sub.retention_mode
                d.retention_expires_at = sub.retention_expires_at
                d.last_http_status = 200
                d.last_error_code = None
                d.last_error_message = None
                d.provider_metadata = ver.provider_metadata
                d.verified_at = now if sub.status == "EXTERNAL_WORM_VERIFIED" else None
                d.updated_at = now
                await db.commit()
                if sub.status == "EXTERNAL_WORM_VERIFIED":
                    telemetry.record_anchor_result(
                        outcome="VERIFIED", checkpoint_seq=d.checkpoint_seq
                    )
            return d
    except AuditAnchorVerificationError as verr:
        now = utc_now()
        telemetry.record_anchor_result(
            outcome="FAILED",
            checkpoint_seq=int(manifest.get("checkpoint_seq", 0)),
            error_code=verr.error_code,
        )
        async with session_factory() as db:
            d = await db.get(AuditAnchorDelivery, delivery_id)
            if d:
                d.status = "ANCHOR_VERIFICATION_FAILED"
                d.last_http_status = verr.http_status
                d.last_error_code = verr.error_code
                d.last_error_message = sanitize_log_text(verr.message)[:500]
                d.updated_at = now
                await db.commit()
            return d
    except AuditAnchorConfigurationError as cerr:
        # Permanent misconfiguration/IAM/retention defect: fail fast without retry storms
        now = utc_now()
        telemetry.record_anchor_result(
            outcome="FAILED",
            checkpoint_seq=int(manifest.get("checkpoint_seq", 0)),
            error_code=cerr.error_code,
        )
        async with session_factory() as db:
            d = await db.get(AuditAnchorDelivery, delivery_id)
            if d:
                d.status = "ANCHOR_FAILED"
                d.last_http_status = cerr.http_status
                d.last_error_code = cerr.error_code
                d.last_error_message = sanitize_log_text(cerr.message)[:500]
                d.updated_at = now
                await db.commit()
            return d
    except (AuditAnchorError, Exception) as exc:
        now = utc_now()
        anchor_circuit.record_failure()
        err_code = getattr(exc, "error_code", type(exc).__name__)
        http_code = getattr(exc, "http_status", None)
        msg = sanitize_log_text(str(getattr(exc, "message", str(exc))))[:500]
        async with session_factory() as db:
            d = await db.get(AuditAnchorDelivery, delivery_id)
            if d:
                exhausted = d.attempt_count >= d.max_attempts
                d.status = "ANCHOR_FAILED" if exhausted else "EXTERNAL_WORM_PENDING"
                d.last_http_status = http_code
                d.last_error_code = err_code
                d.last_error_message = msg
                d.next_retry_at = now + timedelta(
                    seconds=compute_anchor_backoff_seconds(d.attempt_count)
                )
                d.updated_at = now
                await db.commit()
                telemetry.record_anchor_result(
                    outcome="FAILED" if exhausted else "RETRY",
                    checkpoint_seq=d.checkpoint_seq,
                    error_code=err_code,
                )
            return d


async def run_audit_anchor_cycle(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    settings: Settings,
    provider: AuditAnchorProvider | None = None,
    batch_size: int = 5,
) -> int:
    """Reclaim stale leases, seal pending events, and process due WORM deliveries honoring circuit breaker."""
    anchor_circuit = get_anchor_circuit()
    anchor_circuit.threshold = max(1, int(settings.audit_anchor_circuit_threshold))
    anchor_circuit.cooldown_seconds = max(1.0, float(settings.audit_anchor_circuit_cooldown_seconds))

    async with session_factory() as db:
        reclaimed = await reclaim_stale_anchor_deliveries(db, settings=settings)
        unanchored_count = len(
            (
                await db.execute(
                    select(AuditEvent.id).where(
                        ~AuditEvent.id.in_(select(AuditCheckpointLeaf.audit_event_id))
                    )
                )
            ).all()
        )
        if unanchored_count >= max(1, int(settings.audit_anchor_batch_size)):
            await seal_global_merkle_checkpoint(
                db, settings=settings, provider=provider, max_events=500
            )
            await db.commit()
        elif reclaimed:
            await db.commit()

    if not anchor_circuit.allow_request():
        return 0

    now = utc_now()
    async with session_factory() as db:
        stmt = (
            select(AuditAnchorDelivery.id)
            .where(
                AuditAnchorDelivery.status == "EXTERNAL_WORM_PENDING",
                AuditAnchorDelivery.next_retry_at <= now,
                AuditAnchorDelivery.attempt_count < AuditAnchorDelivery.max_attempts,
            )
            .order_by(AuditAnchorDelivery.checkpoint_seq.asc())
            .limit(batch_size)
        )
        due_ids = [row[0] for row in (await db.execute(stmt)).all()]

    processed = 0
    for did in due_ids:
        await process_single_anchor_delivery(
            session_factory, delivery_id=did, settings=settings, provider=provider
        )
        processed += 1
    return processed


async def build_merkle_proof_bundle(
    db: AsyncSession,
    *,
    settings: Settings,
    audit_event_id: str,
) -> dict[str, Any] | None:
    """Build complete self-contained Merkle inclusion proof & manifest proof bundle for an event."""
    leaf = (
        await db.execute(
            select(AuditCheckpointLeaf).where(AuditCheckpointLeaf.audit_event_id == audit_event_id)
        )
    ).scalar_one_or_none()
    if not leaf:
        return None
    root = await db.get(AuditHashRoot, leaf.root_id)
    ev = await db.get(AuditEvent, audit_event_id)
    if not root or not ev:
        return None
    siblings = (
        await db.execute(
            select(AuditCheckpointLeaf)
            .where(AuditCheckpointLeaf.root_id == root.id)
            .order_by(AuditCheckpointLeaf.leaf_index.asc())
        )
    ).scalars().all()
    delivery = (
        await db.execute(
            select(AuditAnchorDelivery).where(AuditAnchorDelivery.root_id == root.id)
        )
    ).scalar_one_or_none()

    all_leaf_hashes = [s.leaf_hash for s in siblings]
    proof_steps = generate_inclusion_proof(all_leaf_hashes, leaf.leaf_index)
    proof_ok = verify_inclusion_proof(
        leaf_hash=leaf.leaf_hash,
        leaf_index=leaf.leaf_index,
        total_leaves=len(all_leaf_hashes),
        proof_steps=proof_steps,
        expected_root=root.root_hash,
    )
    pub_map = await get_all_public_key_map(db, settings)
    pub_b64 = pub_map.get(root.key_id, "")
    sig_ok = bool(
        root.manifest_json
        and pub_b64
        and AuditManifestSigner.verify_manifest(
            root.manifest_json, root.signature_b64, pub_b64
        )
    )
    d_status = delivery.status if delivery else root.anchor_mode
    ext_verified = d_status == "EXTERNAL_WORM_VERIFIED"
    worm_ret_verified = bool(
        ext_verified
        and delivery
        and delivery.retention_mode in {"BUCKET_LOCKED", "OBJECT_LOCKED"}
    )

    return {
        "audit_event_id": audit_event_id,
        "checkpoint_id": root.id,
        "checkpoint_seq": root.checkpoint_seq,
        "user_id": ev.user_id,
        "user_chain_seq": ev.user_chain_seq,
        "global_seq": leaf.global_seq,
        "event_hash": ev.event_hash,
        "leaf_index": leaf.leaf_index,
        "total_leaves": len(all_leaf_hashes),
        "leaf_hash": leaf.leaf_hash,
        "merkle_root": root.root_hash,
        "merkle_construction_version": root.merkle_construction_version,
        "proof_steps": proof_steps,
        "merkle_proof_valid": proof_ok,
        "signature_valid": sig_ok,
        "key_id": root.key_id,
        "public_key_b64": pub_b64,
        "signature_b64": root.signature_b64,
        "manifest": root.manifest_json,
        "manifest_sha256": root.manifest_sha256,
        "anchor_status": d_status,
        "external_worm_verified": ext_verified,
        "worm_retention_verified": worm_ret_verified,
        "provider_name": delivery.provider_name if delivery else "local_simulated",
        "bucket_name": delivery.bucket_name if delivery else None,
        "object_key": delivery.object_key if delivery else None,
        "object_generation": delivery.object_generation if delivery else None,
        "retention_mode": delivery.retention_mode if delivery else root.retention_mode,
        "retention_expires_at": (
            delivery.retention_expires_at.isoformat()
            if (delivery and delivery.retention_expires_at)
            else None
        ),
        "external_anchor_ref": root.anchor_uri,
    }


async def get_anchor_delivery_for_root(
    db: AsyncSession, root_id: str | None
) -> AuditAnchorDelivery | None:
    if not root_id:
        return None
    return (
        await db.execute(
            select(AuditAnchorDelivery).where(AuditAnchorDelivery.root_id == root_id)
        )
    ).scalar_one_or_none()


async def get_anchor_health_summary(
    db: AsyncSession,
    *,
    settings: Settings,
    provider: AuditAnchorProvider | None = None,
) -> dict[str, Any]:
    """Return non-secret external anchoring health, configuration check, and queue metrics."""
    from sqlalchemy import func

    prov = provider or build_anchor_provider(settings)
    try:
        cfg_check = await prov.validate_config()
    finally:
        if provider is None:
            await prov.aclose()
    counts_rows = (
        await db.execute(
            select(AuditAnchorDelivery.status, func.count(AuditAnchorDelivery.id)).group_by(
                AuditAnchorDelivery.status
            )
        )
    ).all()
    counts = {str(st): int(cnt) for st, cnt in counts_rows}
    latest_seq_val = (
        await db.execute(
            select(AuditHashRoot.checkpoint_seq)
            .where(AuditHashRoot.checkpoint_seq.is_not(None))
            .order_by(AuditHashRoot.checkpoint_seq.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    signer = build_default_signer(settings)
    region_val = (
        settings.audit_anchor_gcs_region
        if settings.audit_anchor_provider == "gcs_worm"
        else "local"
    )
    return {
        "provider_name": prov.provider_name,
        "environment": settings.app_env,
        "region": region_val,
        "require_locked_retention": settings.audit_anchor_require_locked_retention,
        "min_retention_days": settings.audit_anchor_min_retention_days,
        "external_worm_configured": settings.audit_anchor_provider == "gcs_worm",
        "config_valid": bool(cfg_check.get("configured", False)),
        "validation_error": cfg_check.get("error"),
        "active_key_id": signer.key_id,
        "signer_trust_level": signer.trust_level,
        "latest_checkpoint_seq": int(latest_seq_val or 0),
        "pending_count": counts.get("EXTERNAL_WORM_PENDING", 0)
        + counts.get("EXTERNAL_WORM_CLAIMED", 0),
        "failed_count": counts.get("ANCHOR_FAILED", 0)
        + counts.get("ANCHOR_VERIFICATION_FAILED", 0),
        "verified_external_count": counts.get("EXTERNAL_WORM_VERIFIED", 0),
        "simulated_count": counts.get("SIMULATED_LOCAL", 0),
    }


async def verify_single_checkpoint(
    db: AsyncSession,
    *,
    settings: Settings,
    checkpoint_id: str,
    verify_external_storage: bool = False,
    provider: AuditAnchorProvider | None = None,
) -> dict[str, Any] | None:
    """Verify manifest hash, Ed25519 signature (historical keys), prev hash link, and optional external read-back."""
    root = await db.get(AuditHashRoot, checkpoint_id)
    if not root:
        return None
    delivery = await get_anchor_delivery_for_root(db, root.id)
    pub_keys = await get_all_public_key_map(db, settings)
    manifest = root.manifest_json
    manifest_valid = False
    sig_valid = False
    chain_link_valid = False

    if manifest and root.manifest_sha256:
        recomputed_sha = compute_manifest_sha256(manifest)
        manifest_valid = (
            recomputed_sha == root.manifest_sha256
            and manifest.get("merkle_root") == root.root_hash
            and manifest.get("checkpoint_id") == root.id
        )
        pub_b64 = pub_keys.get(root.key_id, "")
        sig_valid = bool(
            pub_b64
            and AuditManifestSigner.verify_manifest(manifest, root.signature_b64, pub_b64)
        )
        if root.checkpoint_seq and root.checkpoint_seq > 1:
            prev_root = (
                await db.execute(
                    select(AuditHashRoot).where(
                        AuditHashRoot.checkpoint_seq == (root.checkpoint_seq - 1)
                    )
                )
            ).scalar_one_or_none()
            chain_link_valid = bool(
                prev_root
                and prev_root.manifest_sha256
                and manifest.get("previous_checkpoint_hash") == prev_root.manifest_sha256
            )
        elif root.checkpoint_seq == 1:
            chain_link_valid = manifest.get("previous_checkpoint_hash") == GENESIS_CHECKPOINT_HASH

    ext_verified = bool(delivery and delivery.status == "EXTERNAL_WORM_VERIFIED")
    worm_verified = bool(
        ext_verified
        and delivery
        and delivery.retention_mode in {"BUCKET_LOCKED", "OBJECT_LOCKED"}
    )
    failure_reason: str | None = delivery.last_error_message if delivery else None

    if (
        verify_external_storage
        and delivery
        and delivery.provider_name != "local_simulated"
        and manifest
        and root.manifest_sha256
    ):
        prov = provider or build_anchor_provider(settings)
        envelope = canonical_external_envelope_bytes(
            manifest=manifest,
            manifest_sha256=root.manifest_sha256,
            signature_b64=root.signature_b64,
        )
        if delivery.object_key:
            try:
                ver = await prov.verify_checkpoint(
                    object_key=delivery.object_key,
                    expected_bytes=envelope,
                    expected_generation=delivery.object_generation,
                )
            finally:
                if provider is None:
                    await prov.aclose()
            ext_verified = bool(
                ver.content_verified
                and ver.version_verified
                and ver.status == "EXTERNAL_WORM_VERIFIED"
            )
            worm_verified = bool(ver.worm_retention_verified)
            if not ext_verified:
                failure_reason = ver.failure_reason

    if not (manifest_valid and sig_valid and chain_link_valid):
        overall = "FAILED"
    elif ext_verified and worm_verified:
        overall = "EXTERNALLY_WORM_VERIFIED"
    elif delivery and delivery.status in {"ANCHOR_FAILED", "ANCHOR_VERIFICATION_FAILED"}:
        overall = "EXTERNAL_VERIFICATION_FAILED"
    elif delivery and delivery.status in {"EXTERNAL_WORM_PENDING", "EXTERNAL_WORM_CLAIMED"}:
        overall = "PENDING_EXTERNAL_ANCHOR"
    else:
        overall = "VALID_SIMULATED_LOCAL_ONLY"

    return {
        "checkpoint_id": root.id,
        "checkpoint_seq": root.checkpoint_seq or 0,
        "signature_valid": sig_valid,
        "manifest_valid": manifest_valid,
        "chain_link_valid": chain_link_valid,
        "external_object_verified": ext_verified,
        "worm_retention_verified": worm_verified,
        "anchor_status": delivery.status if delivery else root.anchor_mode,
        "overall_verification_status": overall,
        "failure_reason": failure_reason,
        "verified_at": utc_now(),
    }


async def verify_user_audit_chain_detailed(
    db: AsyncSession,
    *,
    settings: Settings,
    user_id: str,
) -> dict[str, Any]:
    """Return full verification flags plus latest AuditHashRoot & AuditAnchorDelivery metadata."""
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

    pub_keys = await get_all_public_key_map(db, settings)
    latest_leaf = (
        await db.execute(
            select(AuditCheckpointLeaf)
            .where(AuditCheckpointLeaf.user_id == user_id)
            .order_by(AuditCheckpointLeaf.global_seq.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    latest_root: AuditHashRoot | None = None
    latest_delivery: AuditAnchorDelivery | None = None
    anchor_verified = False

    if latest_leaf and events:
        latest_root = await db.get(AuditHashRoot, latest_leaf.root_id)
        if latest_root:
            latest_delivery = await get_anchor_delivery_for_root(db, latest_root.id)
            proof_bundle = await build_merkle_proof_bundle(
                db, settings=settings, audit_event_id=latest_leaf.audit_event_id
            )
            delivery_ok = bool(
                latest_delivery is None
                or latest_delivery.status in {"SIMULATED_LOCAL", "EXTERNAL_WORM_VERIFIED"}
            )
            anchor_verified = bool(
                proof_bundle
                and proof_bundle["merkle_proof_valid"]
                and proof_bundle["signature_valid"]
                and delivery_ok
                and chain_valid
            )
    else:
        latest_root = (
            await db.execute(
                select(AuditHashRoot)
                .where(AuditHashRoot.user_id == user_id)
                .order_by(AuditHashRoot.to_chain_seq.desc(), AuditHashRoot.anchored_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest_root and events:
            latest_delivery = await get_anchor_delivery_for_root(db, latest_root.id)
            root_dt = latest_root.anchored_at
            if root_dt.tzinfo is None:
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
            pub_b64 = pub_keys.get(latest_root.key_id, settings.receipt_ed25519_public_key)
            sig_ok = verify_ed25519_payload(root_payload, latest_root.signature_b64, pub_b64)
            seq_match = any(
                e.user_chain_seq == latest_root.to_chain_seq
                and e.event_hash == latest_root.root_hash
                for e in events
            )
            anchor_verified = bool(sig_ok and seq_match and chain_valid)

    anchor_status = (
        latest_delivery.status
        if latest_delivery
        else (latest_root.anchor_mode if latest_root else "SIMULATED_LOCAL")
    )
    ext_verified = anchor_status == "EXTERNAL_WORM_VERIFIED"
    worm_ret_verified = bool(
        ext_verified
        and latest_delivery
        and latest_delivery.retention_mode in {"BUCKET_LOCKED", "OBJECT_LOCKED"}
    )
    return {
        "chain_valid": chain_valid,
        "events": list(events),
        "anchor_verified": anchor_verified,
        "latest_root": latest_root,
        "latest_delivery": latest_delivery,
        "anchor_status": anchor_status,
        "external_worm_verified": ext_verified,
        "worm_retention_verified": worm_ret_verified,
    }


async def verify_user_audit_chain(
    db: AsyncSession,
    *,
    settings: Settings,
    user_id: str,
) -> tuple[bool, list[AuditEvent], bool, AuditHashRoot | None]:
    """Recompute every SHA-256 link in user's audit chain and check latest signed root (4-tuple compat)."""
    res = await verify_user_audit_chain_detailed(db, settings=settings, user_id=user_id)
    return (
        res["chain_valid"],
        res["events"],
        res["anchor_verified"],
        res["latest_root"],
    )
