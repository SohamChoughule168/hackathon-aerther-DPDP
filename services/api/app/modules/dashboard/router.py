"""Screen 1 (My Data Footprint) & Screen 2 (Company Detail View) routes."""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.core.deps import CurrentCitizenDep, DbSessionDep, enforce_citizen_ownership
from app.db.models import ConsentPurpose, Fiduciary, UserConsent, WebhookDelivery
from app.modules.dashboard.exposure import (
    compute_privacy_exposure_index,
    derive_ui_classifications,
)
from app.schemas import (
    DashboardFiduciaryCard,
    DashboardResponse,
    DashboardSummary,
    DataFlowEdge,
    DataFlowNode,
    DataFlowNodeData,
    FiduciaryDetailResponse,
    LanguageCode,
    LocalizedSummary,
    PurposeItem,
    RiskSeverity,
    UIClassification,
)


router = APIRouter(prefix="/api", tags=["Citizen Dashboard"])

_SEV_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


def _localized_title(purpose: ConsentPurpose, lang: str) -> str:
    if lang == "hi":
        return purpose.title_hi
    if lang == "mr":
        return purpose.title_mr
    return purpose.title_en


def _purpose_matches_filters(
    consent: UserConsent,
    purpose: ConsentPurpose,
    *,
    severity: str | None = None,
    category: str | None = None,
) -> bool:
    if severity:
        if severity == "LEGAL_HOLD":
            if (
                purpose.retention_constraint != "STATUTORY_RETENTION_HOLD"
                and consent.retention_status != "FIDUCIARY_LEGAL_HOLD"
            ):
                return False
        elif purpose.risk_level != severity:
            return False
    if category:
        classes = derive_ui_classifications(consent, purpose)
        if category not in classes:
            return False
    return True


@router.get("/dashboard/{user_id}", response_model=DashboardResponse)
async def get_dashboard(
    user_id: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    company: Annotated[str | None, Query()] = None,
    severity: Annotated[str | None, Query()] = None,
    lang: Annotated[LanguageCode | None, Query()] = None,
    category: Annotated[UIClassification | None, Query()] = None,
) -> DashboardResponse:
    enforce_citizen_ownership(principal, user_id)
    eff_lang: LanguageCode = lang or principal.user.preferred_lang  # type: ignore[assignment]

    fiduciaries = (
        await db.execute(select(Fiduciary).order_by(Fiduciary.slug.asc()))
    ).scalars().all()

    uc_rows = (
        await db.execute(
            select(UserConsent, ConsentPurpose)
            .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
            .where(UserConsent.user_id == user_id)
        )
    ).all()
    all_pairs = [(uc, p) for uc, p in uc_rows]

    # Exposure Index is computed across the citizen's complete active footprint regardless of view filters.
    exposure = compute_privacy_exposure_index(all_pairs)

    by_fid: dict[str, list[tuple[UserConsent, ConsentPurpose]]] = {f.id: [] for f in fiduciaries}
    for uc, p in all_pairs:
        by_fid.setdefault(p.fiduciary_id, []).append((uc, p))

    # Last webhook delivery status per fiduciary for this user
    last_wh_rows = (
        await db.execute(
            select(WebhookDelivery)
            .where(WebhookDelivery.user_id == user_id)
            .order_by(WebhookDelivery.created_at.desc())
        )
    ).scalars().all()
    latest_wh_by_fid: dict[str, str] = {}
    for wh in last_wh_rows:
        if wh.fiduciary_id not in latest_wh_by_fid:
            latest_wh_by_fid[wh.fiduciary_id] = wh.status

    cards: list[DashboardFiduciaryCard] = []
    order_map = {"reliance": 0, "best": 1, "tata": 2}
    for fid in sorted(fiduciaries, key=lambda x: order_map.get(x.slug, 99)):
        if company and fid.slug != company:
            continue
        pairs = by_fid.get(fid.id, [])
        filtered_pairs = [
            (uc, p)
            for uc, p in pairs
            if _purpose_matches_filters(uc, p, severity=severity, category=category)
        ]
        if (severity or category) and not filtered_pairs:
            continue

        target_pairs = filtered_pairs if (severity or category) else pairs
        active_opt = sum(
            1
            for uc, p in target_pairs
            if p.processing_basis == "CONSENT"
            and uc.consent_status in ("GRANTED", "WITHDRAWAL_REQUESTED")
        )
        mandatory_cnt = sum(
            1
            for _uc, p in target_pairs
            if p.service_criticality == "ESSENTIAL_FOR_SERVICE" or p.is_mandatory
        )
        legal_hold_cnt = sum(
            1
            for uc, p in target_pairs
            if p.retention_constraint == "STATUTORY_RETENTION_HOLD"
            or uc.retention_status == "FIDUCIARY_LEGAL_HOLD"
        )
        risk_flag_cnt = sum(
            1
            for uc, p in target_pairs
            if "Risk Flag" in derive_ui_classifications(uc, p)
        )
        highest_sev: RiskSeverity = "LOW"
        for _uc, p in target_pairs:
            if _SEV_ORDER.get(p.risk_level, 0) > _SEV_ORDER.get(highest_sev, 0):
                highest_sev = p.risk_level  # type: ignore[assignment]

        cards.append(
            DashboardFiduciaryCard(
                id=fid.id,
                slug=fid.slug,  # type: ignore[arg-type]
                name=fid.name,
                category=fid.category,
                dpdp_score=fid.dpdp_score,
                active_optional_count=active_opt,
                mandatory_count=mandatory_cnt,
                legal_hold_count=legal_hold_cnt,
                risk_flag_count=risk_flag_cnt,
                highest_risk_severity=highest_sev,
                last_webhook_status=latest_wh_by_fid.get(fid.id, "NOT_APPLICABLE"),  # type: ignore[arg-type]
            )
        )

    total_opt_active = sum(
        1
        for uc, p in all_pairs
        if p.processing_basis == "CONSENT"
        and uc.consent_status in ("GRANTED", "WITHDRAWAL_REQUESTED")
    )
    total_mand_or_hold = sum(
        1
        for uc, p in all_pairs
        if p.service_criticality == "ESSENTIAL_FOR_SERVICE"
        or p.retention_constraint == "STATUTORY_RETENTION_HOLD"
        or uc.retention_status == "FIDUCIARY_LEGAL_HOLD"
    )
    total_risk_flags = sum(
        1 for uc, p in all_pairs if "Risk Flag" in derive_ui_classifications(uc, p)
    )

    return DashboardResponse(
        user_id=user_id,
        preferred_lang=eff_lang,
        privacy_exposure_index=exposure,
        summary=DashboardSummary(
            connected_fiduciaries=len(fiduciaries),
            active_optional_consents=total_opt_active,
            mandatory_or_legal_hold_count=total_mand_or_hold,
            risk_flag_count=total_risk_flags,
        ),
        fiduciaries=cards,
    )


@router.get("/fiduciaries/{fid}/consents", response_model=FiduciaryDetailResponse)
async def get_fiduciary_detail(
    fid: str,
    principal: CurrentCitizenDep,
    db: DbSessionDep,
    lang: Annotated[LanguageCode | None, Query()] = None,
    category: Annotated[UIClassification | None, Query()] = None,
) -> FiduciaryDetailResponse:
    eff_lang: LanguageCode = lang or principal.user.preferred_lang  # type: ignore[assignment]
    fiduciary = (
        await db.execute(
            select(Fiduciary).where((Fiduciary.slug == fid) | (Fiduciary.id == fid))
        )
    ).scalar_one_or_none()
    if not fiduciary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "FIDUCIARY_NOT_FOUND",
                "message": f"Fiduciary '{fid}' was not found.",
            },
        )

    rows = (
        await db.execute(
            select(UserConsent, ConsentPurpose)
            .join(ConsentPurpose, UserConsent.purpose_id == ConsentPurpose.id)
            .where(
                UserConsent.user_id == principal.user.id,
                ConsentPurpose.fiduciary_id == fiduciary.id,
            )
            .order_by(ConsentPurpose.id.asc())
        )
    ).all()

    wh_rows = (
        await db.execute(
            select(WebhookDelivery)
            .where(
                WebhookDelivery.user_id == principal.user.id,
                WebhookDelivery.fiduciary_id == fiduciary.id,
            )
            .order_by(WebhookDelivery.created_at.desc())
        )
    ).scalars().all()
    tx_by_consent: dict[str, str] = {}
    latest_wh_fid = "NOT_APPLICABLE"
    for wh in wh_rows:
        if latest_wh_fid == "NOT_APPLICABLE":
            latest_wh_fid = wh.status
        if wh.consent_id not in tx_by_consent and isinstance(wh.ack_payload, dict):
            tx = wh.ack_payload.get("simulator_tx_ref")
            if tx:
                tx_by_consent[wh.consent_id] = str(tx)

    purpose_items: list[PurposeItem] = []
    nodes: list[dict] = [
        DataFlowNode(
            id="citizen-root",
            type="input",
            position={"x": 20, "y": 140},
            data=DataFlowNodeData(
                label=f"{principal.user.display_alias} · Consent Manager",
                status="DATA_BLIND",
                category="Citizen Hub",
            ),
        ).model_dump(),
        DataFlowNode(
            id=f"fid-{fiduciary.slug}",
            position={"x": 290, "y": 140},
            data=DataFlowNodeData(
                label=fiduciary.name,
                status="SIMULATED",
                category="Fiduciary Simulator",
            ),
        ).model_dump(),
    ]
    edges: list[dict] = [
        DataFlowEdge(
            id="e-root-fid",
            source="citizen-root",
            target=f"fid-{fiduciary.slug}",
            label="Signed Webhooks",
            animated=True,
        ).model_dump()
    ]

    all_pairs = [(uc, p) for uc, p in rows]
    for idx, (uc, p) in enumerate(all_pairs):
        ui_classes = derive_ui_classifications(uc, p)
        if category and category not in ui_classes:
            continue
        bullets = p.plain_summary_i18n.get(eff_lang) or p.plain_summary_i18n.get("en") or []
        consequence = (
            p.withdrawal_consequence_i18n.get(eff_lang)
            or p.withdrawal_consequence_i18n.get("en")
            or ""
        )
        title = _localized_title(p, eff_lang)
        purpose_items.append(
            PurposeItem(
                purpose_id=p.id,
                user_consent_id=uc.id,
                purpose_code=p.purpose_code,
                data_type=", ".join(p.data_type or []),
                processing_basis=p.processing_basis,  # type: ignore[arg-type]
                legitimate_use_subground=p.legitimate_use_subground,  # type: ignore[arg-type]
                service_criticality=p.service_criticality,  # type: ignore[arg-type]
                retention_constraint=p.retention_constraint,  # type: ignore[arg-type]
                notice_version_id=uc.notice_version_id or p.default_notice_version_id,
                is_mandatory=p.is_mandatory,
                ui_classifications=ui_classes,
                risk_severity=p.risk_level,  # type: ignore[arg-type]
                risk_reason_code=(
                    "EXCESSIVE_PROFILING" if p.risk_level in ("HIGH", "CRITICAL") else None
                ),
                consent_status=uc.consent_status,  # type: ignore[arg-type]
                processing_status=uc.processing_status,  # type: ignore[arg-type]
                deletion_status=uc.deletion_status,  # type: ignore[arg-type]
                retention_status=uc.retention_status,  # type: ignore[arg-type]
                legal_hold_reason=p.legal_hold_reason,
                legal_hold_basis=p.legal_hold_basis,
                legal_hold_expires_at=p.legal_hold_expires_at,
                last_webhook_status=uc.webhook_delivery_status,  # type: ignore[arg-type]
                last_simulator_tx_ref=tx_by_consent.get(uc.id),
                localized_summary=LocalizedSummary(
                    title=title,
                    bullets=bullets[:3],
                    withdrawal_consequence=consequence,
                ),
            )
        )

        node_id = f"purpose-{p.purpose_code}"
        nodes.append(
            DataFlowNode(
                id=node_id,
                type="output",
                position={"x": 580, "y": 40 + idx * 115},
                data=DataFlowNodeData(
                    label=f"{title} ({uc.processing_status})",
                    status=uc.processing_status,
                    category=", ".join(ui_classes),
                    processing_basis=p.processing_basis,  # type: ignore[arg-type]
                ),
            ).model_dump()
        )
        edges.append(
            DataFlowEdge(
                id=f"e-{fiduciary.slug}-{p.purpose_code}",
                source=f"fid-{fiduciary.slug}",
                target=node_id,
                label=f"{p.processing_basis} · {uc.processing_status}",
                animated=uc.processing_status == "ACTIVE",
            ).model_dump()
        )

    highest_sev: RiskSeverity = "LOW"
    for _uc, p in all_pairs:
        if _SEV_ORDER.get(p.risk_level, 0) > _SEV_ORDER.get(highest_sev, 0):
            highest_sev = p.risk_level  # type: ignore[assignment]

    card = DashboardFiduciaryCard(
        id=fiduciary.id,
        slug=fiduciary.slug,  # type: ignore[arg-type]
        name=fiduciary.name,
        category=fiduciary.category,
        dpdp_score=fiduciary.dpdp_score,
        active_optional_count=sum(
            1
            for uc, p in all_pairs
            if p.processing_basis == "CONSENT"
            and uc.consent_status in ("GRANTED", "WITHDRAWAL_REQUESTED")
        ),
        mandatory_count=sum(
            1
            for _uc, p in all_pairs
            if p.service_criticality == "ESSENTIAL_FOR_SERVICE" or p.is_mandatory
        ),
        legal_hold_count=sum(
            1
            for uc, p in all_pairs
            if p.retention_constraint == "STATUTORY_RETENTION_HOLD"
            or uc.retention_status == "FIDUCIARY_LEGAL_HOLD"
        ),
        risk_flag_count=sum(
            1
            for uc, p in all_pairs
            if "Risk Flag" in derive_ui_classifications(uc, p)
        ),
        highest_risk_severity=highest_sev,
        last_webhook_status=latest_wh_fid,  # type: ignore[arg-type]
    )

    return FiduciaryDetailResponse(
        fiduciary=card,
        data_flow_graph={"nodes": nodes, "edges": edges},
        purposes=purpose_items,
    )
