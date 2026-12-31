"""Audit ledger, receipt/chain/root verification, 7-yr notices, and JSON/PDF export routes."""
from __future__ import annotations

import io
from datetime import datetime, timezone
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
    AuditEvent,
    AuditHashRoot,
    ConsentNotice,
    ConsentPurpose,
    ConsentReceipt,
    Fiduciary,
    UserConsent,
    WebhookDelivery,
)
from app.modules.audit.service import verify_user_audit_chain
from app.schemas import (
    AuditExportJson,
    AuditHashRoot as AuditHashRootSchema,
    AuditHistoryResponse,
    AuditTimelineItem,
    ChainVerificationResponse,
    LanguageCode,
    NoticeRecord,
    ReceiptVerificationResponse,
)


router = APIRouter(prefix="/api", tags=["Audit & Exports"])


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

        items.append(
            AuditTimelineItem(
                audit_event_id=ev.id,
                user_id=ev.user_id,
                user_chain_seq=ev.user_chain_seq,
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


def _to_root_schema(root: AuditHashRoot) -> AuditHashRootSchema:
    scope: Any = "PER_USER" if "PER_USER" in root.root_scope else "GLOBAL_MERKLE"
    return AuditHashRootSchema(
        root_id=root.id,
        anchor_scope=scope,
        max_user_chain_seq=root.to_chain_seq,
        merkle_or_chain_root=root.root_hash,
        event_count=root.event_count,
        ed25519_anchor_signature=root.signature_b64,
        key_id=root.key_id,
        external_anchor_ref=root.anchor_uri,
        anchor_mode=root.anchor_mode,
        anchored_at=root.anchored_at,
    )


@router.get("/audit/roots/{user_id}")
async def get_audit_roots(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
):
    enforce_citizen_ownership(principal, user_id)
    roots = (
        await db.execute(
            select(AuditHashRoot)
            .where(AuditHashRoot.user_id == user_id)
            .order_by(AuditHashRoot.to_chain_seq.desc(), AuditHashRoot.anchored_at.desc())
        )
    ).scalars().all()
    return {"roots": [_to_root_schema(r).model_dump(mode="json") for r in roots]}


@router.get("/audit/verify-chain/{user_id}", response_model=ChainVerificationResponse)
async def verify_audit_chain_endpoint(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    settings: SettingsDep,
) -> ChainVerificationResponse:
    enforce_citizen_ownership(principal, user_id)
    chain_ok, events, anchor_ok, latest_root = await verify_user_audit_chain(
        db, settings=settings, user_id=user_id
    )
    return ChainVerificationResponse(
        user_id=user_id,
        chain_valid=chain_ok,
        event_count=len(events),
        latest_chain_seq=events[-1].user_chain_seq if events else 0,
        latest_event_hash=events[-1].event_hash if events else None,
        anchor_verified=anchor_ok,
        latest_root=_to_root_schema(latest_root) if latest_root else None,
        verified_at=utc_now(),
        scope_notice=(
            "Verifies internal SHA-256 per-user chain continuity and Ed25519 checkpoint signatures. "
            "Local checkpoint anchor URIs (local://) represent simulated demonstration checkpoints, "
            "not externally notarized legal immutability."
        ),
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

    sig_valid = verify_ed25519_payload(
        receipt.payload_json,
        receipt.signature_b64,
        settings.receipt_ed25519_public_key,
    )
    chain_ok, events, anchor_ok, _root = await verify_user_audit_chain(
        db, settings=settings, user_id=receipt.user_id
    )
    linked_event_present = any(e.id == receipt.audit_event_id for e in events)
    return ReceiptVerificationResponse(
        receipt_id=receipt.id,
        receipt_ref=f"{receipt.receipt_type}:{receipt.id[:8]}",
        signature_valid=bool(sig_valid),
        hash_chain_valid=bool(chain_ok and linked_event_present),
        anchor_verified=bool(anchor_ok),
        verified_at=utc_now(),
        scope_notice=(
            "Verifies cryptographic Ed25519 signature over the Consent Manager receipt and links it "
            "into the citizen's SHA-256 chain. Proves what instruction was logged and simulated fiduciary ACK received; "
            "does NOT prove real-world deletion inside live corporate systems."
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

    story.append(Paragraph("2. Hash Chain & Checkpoint Verification", h2_style))
    cv = export_obj.chain_verification
    root_hash = export_obj.anchor_proof.merkle_or_chain_root[:24] + "..." if export_obj.anchor_proof else "N/A"
    anchor_mode = export_obj.anchor_proof.anchor_mode if export_obj.anchor_proof else "NONE"
    story.append(
        Paragraph(
            f"Chain Valid: <b>{cv.chain_valid}</b> | Events: {cv.event_count} | "
            f"Anchor Verified: <b>{cv.anchor_verified}</b> ({anchor_mode}) | Root Prefix: {root_hash}",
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
    ev_rows = [["Seq", "Timestamp (UTC)", "Fiduciary", "Action", "Webhook", "Event Hash (Prefix)"]]
    for ev in export_obj.audit_events[:40]:
        ev_rows.append(
            [
                str(ev.user_chain_seq),
                ev.created_at.astimezone(timezone.utc).strftime("%d/%m/%Y %H:%M"),
                ev.fiduciary_slug,
                ev.action[:26],
                ev.webhook_status,
                ev.event_hash[:20] + "...",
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
    chain_ok, events, anchor_ok, latest_root = await verify_user_audit_chain(
        db, settings=settings, user_id=user_id
    )

    # Load all referenced 7-year versioned consent_notices
    notice_ids = {
        ev.notice_version_id for ev in timeline if ev.notice_version_id
    }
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
                select(ConsentNotice).where(
                    ConsentNotice.notice_version_id.in_(list(notice_ids))
                )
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

    root_schema = _to_root_schema(latest_root) if latest_root else None
    chain_resp = ChainVerificationResponse(
        user_id=user_id,
        chain_valid=chain_ok,
        event_count=len(events),
        latest_chain_seq=events[-1].user_chain_seq if events else 0,
        latest_event_hash=events[-1].event_hash if events else None,
        anchor_verified=anchor_ok,
        latest_root=root_schema,
        verified_at=utc_now(),
        scope_notice=(
            "Per-user SHA-256 chain & checkpoint verification completed against local database and signing key."
        ),
    )

    export_obj = AuditExportJson(
        generated_at=utc_now(),
        user_id=user_id,
        display_alias=principal.user.display_alias,
        what_this_proves=[
            "That consent grants, denials, withdrawals, Sec 7(a) cessation notices, and sharing logs were recorded in tamper-evident order.",
            "That each recorded event carries an exact SHA-256 link, notice snapshot version reference, and Ed25519 receipt signature.",
            "That the simulated fiduciary webhook acknowledgement (simulated) was HMAC-verified with directional keys.",
        ],
        what_this_does_not_prove=[
            "Does NOT prove real-world enterprise database connectivity or physical erasure at actual Reliance, BEST, or Tata systems.",
            "Does NOT constitute statutory registration under Rule 4 / First Schedule of DPDP Rules 2025.",
            "Does NOT guarantee erasure of records bound by active statutory legal holds.",
        ],
        receipt_public_keys={settings.receipt_key_id: settings.receipt_ed25519_public_key},
        anchor_proof=root_schema,
        chain_verification=chain_resp,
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
