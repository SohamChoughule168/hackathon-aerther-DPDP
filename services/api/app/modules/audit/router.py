"""Audit ledger, Merkle proofs, external WORM checkpoint verification, 7-yr notices, and JSON/PDF exports."""
from __future__ import annotations

import io
from datetime import timezone
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Response, status
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select

from app.core.deps import (
    CurrentCitizenDep,
    DbSessionDep,
    SettingsDep,
    enforce_citizen_ownership,
)
from app.core.security import verify_ed25519_payload
from app.db.base import utc_now
from app.db.models import (
    AuditAnchorDelivery,
    AuditCheckpointLeaf,
    AuditEvent,
    AuditHashRoot,
    ConsentNotice,
    ConsentPurpose,
    ConsentReceipt,
    Fiduciary,
    UserConsent,
    WebhookDelivery,
)
from app.modules.audit.service import (
    build_merkle_proof_bundle,
    get_anchor_delivery_for_root,
    get_anchor_health_summary,
    verify_single_checkpoint,
    verify_user_audit_chain_detailed,
)
from app.modules.audit.signer import get_all_public_key_map, get_signing_key_status_map
from app.schemas import (
    AnchorCheckpointDetail,
    AnchorHealthResponse,
    AnchorVerifyResponse,
    AuditExportJson,
    AuditHashRoot as AuditHashRootSchema,
    AuditHistoryResponse,
    AuditTimelineItem,
    ChainVerificationResponse,
    LanguageCode,
    MerkleProofBundle,
    NoticeRecord,
    ReceiptVerificationResponse,
)


router = APIRouter(prefix="/api", tags=["Audit & Exports"])


def _to_root_schema(
    root: AuditHashRoot, delivery: AuditAnchorDelivery | None = None
) -> AuditHashRootSchema:
    scope: Any = "PER_USER" if "PER_USER" in root.root_scope else "GLOBAL_MERKLE"
    mode = delivery.status if delivery else root.anchor_mode
    ext_verified = mode == "EXTERNAL_WORM_VERIFIED"
    worm_ret_verified = bool(
        ext_verified
        and delivery
        and delivery.retention_mode in {"BUCKET_LOCKED", "OBJECT_LOCKED"}
    )
    return AuditHashRootSchema(
        root_id=root.id,
        anchor_scope=scope,
        checkpoint_seq=root.checkpoint_seq,
        max_user_chain_seq=root.to_chain_seq,
        merkle_or_chain_root=root.root_hash,
        merkle_construction_version=root.merkle_construction_version,
        manifest_sha256=root.manifest_sha256,
        prev_checkpoint_hash=root.prev_checkpoint_hash,
        from_global_seq=root.from_global_seq,
        to_global_seq=root.to_global_seq,
        event_count=root.event_count,
        ed25519_anchor_signature=root.signature_b64,
        key_id=root.key_id,
        external_anchor_ref=root.anchor_uri,
        anchor_mode=mode,
        provider_name=delivery.provider_name if delivery else "local_simulated",
        object_key=delivery.object_key if delivery else None,
        object_generation=delivery.object_generation if delivery else None,
        retention_mode=delivery.retention_mode if delivery else root.retention_mode,
        retention_expires_at=(
            delivery.retention_expires_at if delivery else root.retention_expires_at
        ),
        external_worm_verified=ext_verified,
        worm_retention_verified=worm_ret_verified,
        last_error_code=delivery.last_error_code if delivery else None,
        anchored_at=root.anchored_at,
    )


def _to_checkpoint_detail(
    root: AuditHashRoot, delivery: AuditAnchorDelivery | None
) -> AnchorCheckpointDetail:
    d_status = delivery.status if delivery else root.anchor_mode
    ext_verified = d_status == "EXTERNAL_WORM_VERIFIED"
    worm_ret_verified = bool(
        ext_verified
        and delivery
        and delivery.retention_mode in {"BUCKET_LOCKED", "OBJECT_LOCKED"}
    )
    return AnchorCheckpointDetail(
        root_id=root.id,
        checkpoint_seq=root.checkpoint_seq,
        merkle_root=root.root_hash,
        manifest_sha256=root.manifest_sha256,
        prev_checkpoint_hash=root.prev_checkpoint_hash,
        merkle_construction_version=root.merkle_construction_version,
        event_count=root.event_count,
        from_global_seq=root.from_global_seq,
        to_global_seq=root.to_global_seq,
        key_id=root.key_id,
        signature_b64=root.signature_b64,
        manifest=root.manifest_json,
        delivery_id=delivery.id if delivery else None,
        provider_name=delivery.provider_name if delivery else "local_simulated",
        status=d_status,
        bucket_name=delivery.bucket_name if delivery else None,
        object_key=delivery.object_key if delivery else None,
        object_generation=delivery.object_generation if delivery else None,
        retention_mode=delivery.retention_mode if delivery else root.retention_mode,
        retention_expires_at=(
            delivery.retention_expires_at if delivery else root.retention_expires_at
        ),
        attempt_count=delivery.attempt_count if delivery else 0,
        max_attempts=delivery.max_attempts if delivery else 5,
        last_error_code=delivery.last_error_code if delivery else None,
        last_error_message=delivery.last_error_message if delivery else None,
        external_worm_verified=ext_verified,
        worm_retention_verified=worm_ret_verified,
        anchored_at=root.anchored_at,
        verified_at=delivery.verified_at if delivery else None,
    )


async def _load_user_timeline(
    db: DbSessionDep,
    user_id: str,
    fiduciary_slug: str | None = None,
) -> tuple[list[AuditTimelineItem], dict[str, Fiduciary]]:
    fids = (await db.execute(select(Fiduciary))).scalars().all()
    fid_map = {f.id: f for f in fids}
    slug_to_id = {f.slug: f.id for f in fids}

    stmt = (
        select(AuditEvent)
        .where(AuditEvent.user_id == user_id)
        .order_by(AuditEvent.user_chain_seq.desc())
    )
    if fiduciary_slug:
        target_fid = slug_to_id.get(fiduciary_slug)
        if not target_fid:
            return [], fid_map
        stmt = stmt.where(AuditEvent.fiduciary_id == target_fid)

    events = (await db.execute(stmt)).scalars().all()
    receipts = (
        await db.execute(select(ConsentReceipt).where(ConsentReceipt.user_id == user_id))
    ).scalars().all()
    receipt_by_ev = {r.audit_event_id: r for r in receipts}

    deliveries = (
        await db.execute(select(WebhookDelivery).where(WebhookDelivery.user_id == user_id))
    ).scalars().all()
    del_by_corr = {d.correlation_id: d for d in deliveries}

    uc_rows = (
        await db.execute(
            select(UserConsent, ConsentPurpose)
            .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
            .where(UserConsent.user_id == user_id)
        )
    ).all()
    purpose_by_uc = {uc.id: p for uc, p in uc_rows}

    leaves = (
        await db.execute(select(AuditCheckpointLeaf).where(AuditCheckpointLeaf.user_id == user_id))
    ).scalars().all()
    leaf_by_ev = {lf.audit_event_id: lf for lf in leaves}
    root_ids = {lf.root_id for lf in leaves}
    roots_map: dict[str, AuditHashRoot] = {}
    anchor_del_map: dict[str, AuditAnchorDelivery] = {}
    if root_ids:
        roots_rows = (
            await db.execute(select(AuditHashRoot).where(AuditHashRoot.id.in_(list(root_ids))))
        ).scalars().all()
        roots_map = {r.id: r for r in roots_rows}
        ad_rows = (
            await db.execute(
                select(AuditAnchorDelivery).where(AuditAnchorDelivery.root_id.in_(list(root_ids)))
            )
        ).scalars().all()
        anchor_del_map = {ad.root_id: ad for ad in ad_rows}

    items: list[AuditTimelineItem] = []
    for ev in events:
        fid_obj = fid_map.get(ev.fiduciary_id or "")
        receipt = receipt_by_ev.get(ev.id)
        delivery = del_by_corr.get(ev.correlation_id)
        purpose = purpose_by_uc.get(ev.consent_id or "")
        state_src = ev.new_state if isinstance(ev.new_state, dict) else {}

        tx_ref = state_src.get("simulator_tx_ref")
        if not tx_ref and delivery and isinstance(delivery.ack_payload, dict):
            tx_ref = delivery.ack_payload.get("simulator_tx_ref")

        transferee = None
        if isinstance(ev.sharing_metadata, dict):
            transferee = ev.sharing_metadata.get("transferee_slug")

        leaf = leaf_by_ev.get(ev.id)
        cp_root = roots_map.get(leaf.root_id) if leaf else None
        cp_del = anchor_del_map.get(leaf.root_id) if leaf else None
        cp_status = (
            cp_del.status
            if cp_del
            else (cp_root.anchor_mode if cp_root else "SIMULATED_LOCAL")
        )

        items.append(
            AuditTimelineItem(
                audit_event_id=ev.id,
                user_id=ev.user_id,
                user_chain_seq=ev.user_chain_seq,
                global_seq=leaf.global_seq if leaf else None,
                checkpoint_id=leaf.root_id if leaf else None,
                checkpoint_seq=cp_root.checkpoint_seq if cp_root else None,
                anchor_status=cp_status,
                external_worm_verified=(cp_status == "EXTERNAL_WORM_VERIFIED"),
                fiduciary_slug=fid_obj.slug if fid_obj else "system",
                user_consent_id=ev.consent_id,
                transferee_fiduciary_slug=transferee,
                correlation_id=ev.correlation_id,
                idempotency_key=delivery.idempotency_key if delivery else None,
                action=ev.action,
                processing_basis=state_src.get(
                    "processing_basis",
                    purpose.processing_basis if purpose else "CONSENT",
                ),
                legitimate_use_subground=state_src.get(
                    "legitimate_use_subground",
                    purpose.legitimate_use_subground if purpose else "NONE",
                ),
                service_criticality=state_src.get(
                    "service_criticality",
                    purpose.service_criticality if purpose else "OPTIONAL",
                ),
                retention_constraint=state_src.get(
                    "retention_constraint",
                    purpose.retention_constraint if purpose else "NONE_BEYOND_RULE4_AUDIT",
                ),
                reason_code=state_src.get("reason_code"),
                notice_version_id=ev.notice_version_id,
                notice_snapshot_hash=ev.notice_snapshot_hash or "",
                sharing_metadata=ev.sharing_metadata,
                before_state=ev.prior_state,
                after_state=state_src,
                webhook_status=ev.webhook_status,  # type: ignore[arg-type]
                simulator_tx_ref=str(tx_ref) if tx_ref else None,
                receipt_id=receipt.id if receipt else None,
                receipt_key_id=receipt.key_id if receipt else None,
                ed25519_signature=receipt.signature_b64 if receipt else None,
                event_hash=ev.event_hash,
                prev_event_hash=ev.prev_event_hash or f"GENESIS:{ev.user_id}",
                created_at=ev.created_at,
            )
        )
    return items, fid_map


@router.get("/audit/history/{user_id}", response_model=AuditHistoryResponse)
async def get_audit_history(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    fiduciary: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> AuditHistoryResponse:
    enforce_citizen_ownership(principal, user_id)
    all_items, _ = await _load_user_timeline(db, user_id, fiduciary_slug=fiduciary)
    start = (page - 1) * limit
    sliced = all_items[start : start + limit]
    return AuditHistoryResponse(user_id=user_id, total=len(all_items), page=page, items=sliced)


@router.get("/notices/{notice_version_id}", response_model=NoticeRecord)
async def get_notice_record(
    notice_version_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    lang: Annotated[LanguageCode | None, Query()] = None,
) -> NoticeRecord:
    notice = await db.get(ConsentNotice, notice_version_id)
    if not notice:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "NOTICE_NOT_FOUND",
                "message": "Requested consent notice version was not found.",
            },
        )
    fid = await db.get(Fiduciary, notice.fiduciary_id)
    eff_lang: LanguageCode = lang or principal.user.preferred_lang  # type: ignore[assignment]
    pack = notice.language_pack_i18n.get(eff_lang) or notice.language_pack_i18n.get("en") or {}
    return NoticeRecord(
        notice_version_id=notice.notice_version_id,
        fiduciary_slug=fid.slug if fid else "unknown",
        purpose_code=notice.purpose_code,
        notice_version=notice.notice_version,
        lang=eff_lang,
        title=str(pack.get("title", notice.purpose_code)),
        full_notice_text=str(pack.get("full_notice_text", "")),
        notice_payload_json=notice.language_pack_i18n,
        notice_sha256=notice.notice_snapshot_hash,
        retention_until=notice.retention_until,
        created_at=notice.created_at,
    )


@router.get("/audit/roots/{user_id}")
async def get_audit_roots(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
):
    enforce_citizen_ownership(principal, user_id)
    root_ids_rows = (
        await db.execute(
            select(AuditCheckpointLeaf.root_id)
            .where(AuditCheckpointLeaf.user_id == user_id)
            .distinct()
        )
    ).all()
    root_ids = [r[0] for r in root_ids_rows]

    roots: list[AuditHashRoot] = []
    if root_ids:
        roots.extend(
            (
                await db.execute(
                    select(AuditHashRoot)
                    .where(AuditHashRoot.id.in_(root_ids))
                    .order_by(AuditHashRoot.checkpoint_seq.desc(), AuditHashRoot.anchored_at.desc())
                )
            ).scalars().all()
        )
    legacy_roots = (
        await db.execute(
            select(AuditHashRoot)
            .where(AuditHashRoot.user_id == user_id)
            .order_by(AuditHashRoot.to_chain_seq.desc(), AuditHashRoot.anchored_at.desc())
        )
    ).scalars().all()
    seen_ids = {r.id for r in roots}
    for lr in legacy_roots:
        if lr.id not in seen_ids:
            roots.append(lr)

    deliveries_map: dict[str, AuditAnchorDelivery] = {}
    if roots:
        ad_rows = (
            await db.execute(
                select(AuditAnchorDelivery).where(
                    AuditAnchorDelivery.root_id.in_([r.id for r in roots])
                )
            )
        ).scalars().all()
        deliveries_map = {ad.root_id: ad for ad in ad_rows}

    return {
        "roots": [_to_root_schema(r, deliveries_map.get(r.id)).model_dump(mode="json") for r in roots]
    }


@router.get("/audit/checkpoints")
async def list_citizen_checkpoints(
    principal: CurrentCitizenDep,
    db: DbSessionDep,
) -> dict[str, Any]:
    root_ids_rows = (
        await db.execute(
            select(AuditCheckpointLeaf.root_id)
            .where(AuditCheckpointLeaf.user_id == principal.user.id)
            .distinct()
        )
    ).all()
    root_ids = [r[0] for r in root_ids_rows]
    if not root_ids:
        return {"checkpoints": []}
    roots = (
        await db.execute(
            select(AuditHashRoot)
            .where(AuditHashRoot.id.in_(root_ids))
            .order_by(AuditHashRoot.checkpoint_seq.desc(), AuditHashRoot.anchored_at.desc())
        )
    ).scalars().all()
    deliveries = (
        await db.execute(
            select(AuditAnchorDelivery).where(AuditAnchorDelivery.root_id.in_(root_ids))
        )
    ).scalars().all()
    del_map = {d.root_id: d for d in deliveries}
    return {
        "checkpoints": [
            _to_checkpoint_detail(r, del_map.get(r.id)).model_dump(mode="json") for r in roots
        ]
    }


@router.get("/audit/checkpoints/{checkpoint_id}", response_model=AnchorCheckpointDetail)
async def get_citizen_checkpoint_detail(
    checkpoint_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
) -> AnchorCheckpointDetail:
    root = await db.get(AuditHashRoot, checkpoint_id)
    if not root:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error_code": "CHECKPOINT_NOT_FOUND", "message": "Audit checkpoint not found."},
        )
    owns_leaf = (
        await db.execute(
            select(AuditCheckpointLeaf.id)
            .where(
                AuditCheckpointLeaf.root_id == checkpoint_id,
                AuditCheckpointLeaf.user_id == principal.user.id,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if owns_leaf is None and root.user_id != principal.user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error_code": "FORBIDDEN",
                "message": "Checkpoint does not cover any records owned by current citizen.",
            },
        )
    delivery = await get_anchor_delivery_for_root(db, root.id)
    return _to_checkpoint_detail(root, delivery)


@router.post("/audit/checkpoints/{checkpoint_id}/verify", response_model=AnchorVerifyResponse)
async def verify_checkpoint_endpoint(
    checkpoint_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
    verify_external: Annotated[bool, Query()] = False,
) -> AnchorVerifyResponse:
    root = await db.get(AuditHashRoot, checkpoint_id)
    if not root:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error_code": "CHECKPOINT_NOT_FOUND", "message": "Audit checkpoint not found."},
        )
    owns_leaf = (
        await db.execute(
            select(AuditCheckpointLeaf.id)
            .where(
                AuditCheckpointLeaf.root_id == checkpoint_id,
                AuditCheckpointLeaf.user_id == principal.user.id,
            )
            .limit(1)
        )
    ).scalar_one_or_none()
    if owns_leaf is None and root.user_id != principal.user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error_code": "FORBIDDEN",
                "message": "Checkpoint does not cover records owned by current citizen.",
            },
        )
    res = await verify_single_checkpoint(
        db,
        settings=settings,
        checkpoint_id=checkpoint_id,
        verify_external_storage=verify_external,
    )
    assert res is not None
    return AnchorVerifyResponse(**res)


@router.get("/audit/events/{audit_event_id}/proof", response_model=MerkleProofBundle)
async def get_event_merkle_proof(
    audit_event_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
) -> MerkleProofBundle:
    ev = await db.get(AuditEvent, audit_event_id)
    if not ev:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error_code": "AUDIT_EVENT_NOT_FOUND", "message": "Audit event not found."},
        )
    enforce_citizen_ownership(principal, ev.user_id)
    bundle = await build_merkle_proof_bundle(
        db, settings=settings, audit_event_id=audit_event_id
    )
    if not bundle:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "CHECKPOINT_PENDING",
                "message": "Audit event has not yet been sealed into a Merkle checkpoint.",
            },
        )
    return MerkleProofBundle(**bundle)


@router.get("/audit/anchor/health", response_model=AnchorHealthResponse)
async def get_citizen_anchor_health(
    _principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
) -> AnchorHealthResponse:
    summary = await get_anchor_health_summary(db, settings=settings)
    return AnchorHealthResponse(**summary)


@router.get("/audit/verify-chain/{user_id}", response_model=ChainVerificationResponse)
async def verify_audit_chain_endpoint(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
) -> ChainVerificationResponse:
    enforce_citizen_ownership(principal, user_id)
    det = await verify_user_audit_chain_detailed(db, settings=settings, user_id=user_id)
    events = det["events"]
    latest_root = det["latest_root"]
    latest_delivery = det["latest_delivery"]
    ext_verified = bool(det["external_worm_verified"])
    anchor_status = str(det["anchor_status"])
    scope = (
        "Verified per-user SHA-256 chain, domain-separated Merkle proof, Ed25519 manifest signature, "
        "and independently retained external WORM storage object."
        if ext_verified
        else (
            f"Internal SHA-256 chain and Ed25519 signatures checked ({anchor_status}). "
            "Simulated or pending checkpoints do NOT constitute independently notarized external WORM immutability."
        )
    )
    return ChainVerificationResponse(
        user_id=user_id,
        chain_valid=det["chain_valid"],
        event_count=len(events),
        latest_chain_seq=events[-1].user_chain_seq if events else 0,
        latest_event_hash=events[-1].event_hash if events else None,
        anchor_verified=det["anchor_verified"],
        anchor_status=anchor_status,
        external_worm_verified=ext_verified,
        worm_retention_verified=bool(det["worm_retention_verified"]),
        latest_root=_to_root_schema(latest_root, latest_delivery) if latest_root else None,
        verified_at=utc_now(),
        scope_notice=scope,
    )


@router.get("/audit/receipts/{receipt_id}/verify", response_model=ReceiptVerificationResponse)
async def verify_receipt_endpoint(
    receipt_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
) -> ReceiptVerificationResponse:
    receipt = await db.get(ConsentReceipt, receipt_id)
    if not receipt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error_code": "RECEIPT_NOT_FOUND", "message": "Consent receipt not found."},
        )
    enforce_citizen_ownership(principal, receipt.user_id)

    pub_keys = await get_all_public_key_map(db, settings)
    pub_b64 = pub_keys.get(receipt.key_id, settings.receipt_ed25519_public_key)
    sig_valid = verify_ed25519_payload(receipt.payload_json, receipt.signature_b64, pub_b64)
    det = await verify_user_audit_chain_detailed(db, settings=settings, user_id=receipt.user_id)
    events = det["events"]
    linked_event_present = any(e.id == receipt.audit_event_id for e in events)
    return ReceiptVerificationResponse(
        receipt_id=receipt.id,
        receipt_ref=f"{receipt.receipt_type}:{receipt.id[:8]}",
        signature_valid=bool(sig_valid),
        hash_chain_valid=bool(det["chain_valid"] and linked_event_present),
        anchor_verified=bool(det["anchor_verified"]),
        anchor_status=str(det["anchor_status"]),
        external_worm_verified=bool(det["external_worm_verified"]),
        worm_retention_verified=bool(det["worm_retention_verified"]),
        verified_at=utc_now(),
        scope_notice=(
            "Verifies cryptographic Ed25519 signature over the Consent Manager receipt and links it "
            "into the citizen's SHA-256 chain and latest Merkle checkpoint. Proves what instruction was logged "
            "and simulated fiduciary ACK received; does NOT prove real-world deletion inside live corporate systems."
        ),
    )


def _render_audit_pdf(export_obj: AuditExportJson) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
        title="AETHER 27 Consent Audit Export",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AetherTitle", parent=styles["Title"], fontSize=16, textColor=colors.HexColor("#0F2942")
    )
    h2_style = ParagraphStyle(
        "AetherH2", parent=styles["Heading2"], fontSize=11, spaceBefore=10, textColor=colors.HexColor("#0F52BA")
    )
    body_style = ParagraphStyle("AetherBody", parent=styles["BodyText"], fontSize=8.5, leading=11)

    story: list[Any] = []
    story.append(Paragraph("AETHER '27 — DPDP Consent Audit Export (Prototype)", title_style))
    story.append(
        Paragraph(
            f"Citizen Alias: {export_obj.display_alias} | User ID: {export_obj.user_id} | "
            f"Generated: {export_obj.generated_at.astimezone(timezone.utc).strftime('%d/%m/%Y %H:%M:%S UTC')}",
            body_style,
        )
    )
    story.append(
        Paragraph(
            "<b>DISCLOSURE:</b> Unregistered hackathon prototype. Simulated Reliance, BEST, and Tata integrations only.",
            body_style,
        )
    )
    story.append(Spacer(1, 8))

    story.append(Paragraph("1. Cryptographic Proof Boundary", h2_style))
    for item in export_obj.what_this_proves:
        story.append(Paragraph(f"[PROVES] {item}", body_style))
    for item in export_obj.what_this_does_not_prove:
        story.append(Paragraph(f"[DOES NOT PROVE] {item}", body_style))

    story.append(Paragraph("2. Hash Chain, Merkle & WORM Verification", h2_style))
    cv = export_obj.chain_verification
    root_hash = export_obj.anchor_proof.merkle_or_chain_root[:24] + "..." if export_obj.anchor_proof else "N/A"
    anchor_mode = cv.anchor_status
    ext_flag = "VERIFIED EXTERNAL WORM" if cv.external_worm_verified else "LOCAL/UNVERIFIED EXTERNAL"
    story.append(
        Paragraph(
            f"Chain Valid: <b>{cv.chain_valid}</b> | Events: {cv.event_count} | "
            f"Anchor Status: <b>{anchor_mode}</b> ({ext_flag}) | Root Prefix: {root_hash}",
            body_style,
        )
    )

    story.append(Paragraph("3. Current Consent & Retention Snapshot", h2_style))
    snap_rows = [["Fiduciary", "Purpose", "Ground", "Consent", "Processing", "Deletion", "Retention"]]
    for row in export_obj.consents_snapshot:
        snap_rows.append(
            [
                str(row.get("fiduciary_slug", "")),
                str(row.get("purpose_code", ""))[:22],
                str(row.get("processing_basis", "")),
                str(row.get("consent_status", ""))[:18],
                str(row.get("processing_status", "")),
                str(row.get("deletion_status", ""))[:18],
                str(row.get("retention_status", ""))[:18],
            ]
        )
    t1 = Table(snap_rows, repeatRows=1)
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2942")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(t1)

    story.append(Paragraph("4. Chronological Audit Events (Latest First)", h2_style))
    ev_rows = [["Seq", "Timestamp (UTC)", "Fiduciary", "Action", "Anchor", "Event Hash (Prefix)"]]
    for ev in export_obj.audit_events[:40]:
        ev_rows.append(
            [
                str(ev.user_chain_seq),
                ev.created_at.astimezone(timezone.utc).strftime("%d/%m/%Y %H:%M"),
                ev.fiduciary_slug,
                ev.action[:24],
                ev.anchor_status[:22],
                ev.event_hash[:18] + "...",
            ]
        )
    t2 = Table(ev_rows, repeatRows=1)
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1D4ED8")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
            ]
        )
    )
    story.append(t2)
    doc.build(story)
    return buf.getvalue()


@router.get("/audit/export/{user_id}")
async def export_audit_record(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
    format: Annotated[str, Query(pattern="^(json|pdf)$")] = "json",
    fiduciary_slug: Annotated[str | None, Query()] = None,
):
    enforce_citizen_ownership(principal, user_id)
    timeline, fid_map = await _load_user_timeline(db, user_id, fiduciary_slug=fiduciary_slug)
    det = await verify_user_audit_chain_detailed(db, settings=settings, user_id=user_id)
    events = det["events"]
    latest_root = det["latest_root"]
    latest_delivery = det["latest_delivery"]

    notice_ids = {ev.notice_version_id for ev in timeline if ev.notice_version_id}
    uc_rows = (
        await db.execute(
            select(UserConsent, ConsentPurpose)
            .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
            .where(UserConsent.user_id == user_id)
        )
    ).all()
    snapshot_list: list[dict[str, Any]] = []
    for uc, p in uc_rows:
        fid_obj = fid_map.get(p.fiduciary_id)
        if fiduciary_slug and (not fid_obj or fid_obj.slug != fiduciary_slug):
            continue
        if uc.notice_version_id:
            notice_ids.add(uc.notice_version_id)
        snapshot_list.append(
            {
                "user_consent_id": uc.id,
                "fiduciary_slug": fid_obj.slug if fid_obj else "unknown",
                "purpose_code": p.purpose_code,
                "processing_basis": p.processing_basis,
                "legitimate_use_subground": p.legitimate_use_subground,
                "service_criticality": p.service_criticality,
                "retention_constraint": p.retention_constraint,
                "consent_status": uc.consent_status,
                "processing_status": uc.processing_status,
                "deletion_status": uc.deletion_status,
                "retention_status": uc.retention_status,
                "notice_version_id": uc.notice_version_id,
            }
        )

    notices_map: dict[str, NoticeRecord] = {}
    if notice_ids:
        notice_rows = (
            await db.execute(
                select(ConsentNotice).where(ConsentNotice.notice_version_id.in_(list(notice_ids)))
            )
        ).scalars().all()
        lang: LanguageCode = principal.user.preferred_lang  # type: ignore[assignment]
        for nr in notice_rows:
            fid_obj = fid_map.get(nr.fiduciary_id)
            pack = nr.language_pack_i18n.get(lang) or nr.language_pack_i18n.get("en") or {}
            notices_map[nr.notice_version_id] = NoticeRecord(
                notice_version_id=nr.notice_version_id,
                fiduciary_slug=fid_obj.slug if fid_obj else "unknown",
                purpose_code=nr.purpose_code,
                notice_version=nr.notice_version,
                lang=lang,
                title=str(pack.get("title", nr.purpose_code)),
                full_notice_text=str(pack.get("full_notice_text", "")),
                notice_payload_json=nr.language_pack_i18n,
                notice_sha256=nr.notice_snapshot_hash,
                retention_until=nr.retention_until,
                created_at=nr.created_at,
            )

    # Collect per-event Merkle proofs and referenced manifests/deliveries cleanly
    merkle_proofs: dict[str, MerkleProofBundle] = {}
    manifests_by_id: dict[str, dict[str, Any]] = {}
    deliveries_by_id: dict[str, dict[str, Any]] = {}

    for ev in timeline:
        bundle_dict = await build_merkle_proof_bundle(
            db, settings=settings, audit_event_id=ev.audit_event_id
        )
        if bundle_dict:
            bundle = MerkleProofBundle(**bundle_dict)
            merkle_proofs[ev.audit_event_id] = bundle
            cp_id = bundle.checkpoint_id
            if cp_id not in manifests_by_id and bundle.manifest:
                manifests_by_id[cp_id] = {
                    **bundle.manifest,
                    "manifest_sha256": bundle.manifest_sha256,
                    "signature_alg": "Ed25519",
                    "signature_b64": bundle.signature_b64,
                }
            if cp_id not in deliveries_by_id:
                deliveries_by_id[cp_id] = {
                    "checkpoint_id": cp_id,
                    "checkpoint_seq": bundle.checkpoint_seq,
                    "provider_name": bundle.provider_name,
                    "status": bundle.anchor_status,
                    "bucket_name": bundle.bucket_name,
                    "object_key": bundle.object_key,
                    "object_generation": bundle.object_generation,
                    "retention_mode": bundle.retention_mode,
                    "retention_expires_at": bundle.retention_expires_at,
                    "external_worm_verified": bundle.external_worm_verified,
                    "worm_retention_verified": bundle.worm_retention_verified,
                    "external_anchor_ref": bundle.external_anchor_ref,
                }

    pub_keys_map = await get_all_public_key_map(db, settings)
    key_meta_map = await get_signing_key_status_map(db, settings)
    root_schema = _to_root_schema(latest_root, latest_delivery) if latest_root else None
    ext_verified = bool(det["external_worm_verified"])
    anchor_status = str(det["anchor_status"])

    chain_resp = ChainVerificationResponse(
        user_id=user_id,
        chain_valid=det["chain_valid"],
        event_count=len(events),
        latest_chain_seq=events[-1].user_chain_seq if events else 0,
        latest_event_hash=events[-1].event_hash if events else None,
        anchor_verified=det["anchor_verified"],
        anchor_status=anchor_status,
        external_worm_verified=ext_verified,
        worm_retention_verified=bool(det["worm_retention_verified"]),
        latest_root=root_schema,
        verified_at=utc_now(),
        scope_notice=(
            "Per-user SHA-256 chain, Merkle checkpoint proofs, and verified external WORM anchor."
            if ext_verified
            else (
                f"Per-user SHA-256 chain & Merkle proofs checked locally (anchor_status={anchor_status}; "
                "not an externally notarized WORM anchor)."
            )
        ),
    )

    proves_list = [
        "That consent grants, denials, withdrawals, Sec 7(a) cessation notices, and sharing logs were recorded in tamper-evident order.",
        "That each recorded event carries an exact SHA-256 link, notice snapshot version reference, and Ed25519 receipt signature.",
        "That anchored events include a domain-separated Merkle inclusion proof bound to a signed checkpoint manifest.",
        "That the simulated fiduciary webhook acknowledgement (simulated) was HMAC-verified with directional keys.",
    ]
    if ext_verified:
        proves_list.append(
            "That the latest Merkle checkpoint manifest was independently written to, read back from, and locked under external WORM storage."
        )

    does_not_prove_list = [
        "Does NOT prove real-world enterprise database connectivity or physical erasure at actual Reliance, BEST, or Tata systems.",
        "Does NOT constitute statutory registration under Rule 4 / First Schedule of DPDP Rules 2025 or formal DPDP legal compliance.",
        "Does NOT guarantee erasure of records bound by active statutory legal holds.",
    ]
    if not ext_verified:
        does_not_prove_list.append(
            f"External third-party WORM immutability is NOT verified on this export (anchor_status={anchor_status})."
        )

    export_obj = AuditExportJson(
        generated_at=utc_now(),
        user_id=user_id,
        display_alias=principal.user.display_alias,
        what_this_proves=proves_list,
        what_this_does_not_prove=does_not_prove_list,
        receipt_public_keys=pub_keys_map,
        signing_keys_metadata=key_meta_map,
        anchor_proof=root_schema,
        chain_verification=chain_resp,
        checkpoint_manifests=sorted(
            manifests_by_id.values(), key=lambda m: int(m.get("checkpoint_seq", 0))
        ),
        anchor_deliveries=sorted(
            deliveries_by_id.values(), key=lambda d: int(d.get("checkpoint_seq") or 0)
        ),
        merkle_proofs=merkle_proofs,
        notices=notices_map,
        consents_snapshot=snapshot_list,
        audit_events=timeline,
    )

    if format == "pdf":
        pdf_bytes = _render_audit_pdf(export_obj)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="aether-audit-{user_id[:8]}.pdf"',
                "X-Content-Type-Options": "nosniff",
            },
        )

    json_bytes = export_obj.model_dump_json(indent=2).encode("utf-8")
    return Response(
        content=json_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="aether-audit-{user_id[:8]}.json"',
            "X-Content-Type-Options": "nosniff",
        },
    )
