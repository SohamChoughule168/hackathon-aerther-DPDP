"""Deterministic Privacy Exposure Index calculation and UI classification helpers (ADR-006)."""
from __future__ import annotations

from app.db.models import ConsentPurpose, UserConsent
from app.schemas import PrivacyExposureIndex, ScoreBreakdownItem, UIClassification


def compute_privacy_exposure_index(
    rows: list[tuple[UserConsent, ConsentPurpose]],
) -> PrivacyExposureIndex:
    """Compute bounded [0, 100] illustrative non-regulatory Privacy Exposure Index.

    Lower = less optional tracking exposure.
    Formula:
      4 * N_optional_active
    + 8 * N_high_risk_active
    + 4 * N_med_risk_active
    + 5 * N_dlq_or_stuck
    """
    n_optional_active = 0
    n_high_risk_active = 0
    n_med_risk_active = 0
    n_dlq = 0

    for consent, purpose in rows:
        is_opt_granted = (
            purpose.processing_basis == "CONSENT"
            and consent.consent_status == "GRANTED"
        )
        is_processing_live = consent.processing_status == "ACTIVE"

        if is_opt_granted:
            n_optional_active += 1
        if purpose.processing_basis == "CONSENT" and is_processing_live:
            if purpose.risk_level in ("HIGH", "CRITICAL"):
                n_high_risk_active += 1
            elif purpose.risk_level == "MEDIUM":
                n_med_risk_active += 1
        if consent.webhook_delivery_status == "FAILED_DLQ":
            n_dlq += 1

    raw = (
        4 * n_optional_active
        + 8 * n_high_risk_active
        + 4 * n_med_risk_active
        + 5 * n_dlq
    )
    bounded = max(0, min(100, raw))

    breakdown = [
        ScoreBreakdownItem(
            factor="ACTIVE_OPTIONAL_CONSENTS (+4 each)",
            count=n_optional_active,
            delta=4 * n_optional_active,
        ),
        ScoreBreakdownItem(
            factor="ACTIVE_HIGH_RISK_FLAGS (+8 each)",
            count=n_high_risk_active,
            delta=8 * n_high_risk_active,
        ),
        ScoreBreakdownItem(
            factor="ACTIVE_MEDIUM_RISK_FLAGS (+4 each)",
            count=n_med_risk_active,
            delta=4 * n_med_risk_active,
        ),
        ScoreBreakdownItem(
            factor="UNRESOLVED_WEBHOOK_DLQ (+5 each)",
            count=n_dlq,
            delta=5 * n_dlq,
        ),
        ScoreBreakdownItem(
            factor="NON_CONSENT_AND_STATUTORY_GROUNDS (0 weight)",
            count=sum(
                1
                for _c, p in rows
                if p.processing_basis == "LEGITIMATE_USE"
                or p.retention_constraint == "STATUTORY_RETENTION_HOLD"
            ),
            delta=0,
        ),
    ]

    return PrivacyExposureIndex(
        index=bounded,
        methodology_note=(
            "Illustrative non-regulatory UX exposure index [0..100, lower = less optional tracking exposure]. "
            "Not an official DPDP compliance certification score."
        ),
        breakdown=breakdown,
    )


def derive_ui_classifications(
    consent: UserConsent, purpose: ConsentPurpose
) -> list[UIClassification]:
    """Derive non-mutually-exclusive UI categories preserving blueprint visual distinctions."""
    tags: list[UIClassification] = []
    if purpose.service_criticality == "ESSENTIAL_FOR_SERVICE" or purpose.is_mandatory:
        tags.append("Active (Required)")
    elif purpose.processing_basis == "CONSENT":
        tags.append("Optional")

    if (
        purpose.retention_constraint == "STATUTORY_RETENTION_HOLD"
        or consent.retention_status == "FIDUCIARY_LEGAL_HOLD"
        or purpose.legal_hold_reason is not None
    ):
        tags.append("Legal Hold")

    if purpose.risk_level in ("HIGH", "CRITICAL"):
        tags.append("Risk Flag")
    elif purpose.risk_level == "MEDIUM" and consent.processing_status == "ACTIVE":
        tags.append("Risk Flag")

    return tags or ["Optional"]
