"""Pydantic v2 contracts aligned 1-to-1 with docs/api/openapi.yaml and packages/shared-types."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


LanguageCode = Literal["en", "hi", "mr"]
ProcessingBasis = Literal["CONSENT", "LEGITIMATE_USE"]
LegitimateUseSubground = Literal[
    "NONE",
    "SEC_7A_VOLUNTARY",
    "SEC_7B_SUBSIDY",
    "SEC_7D_STATE_DISCLOSURE",
    "SEC_7E_LEGAL_DUTY",
    "SEC_7I_EMPLOYMENT",
]
ServiceCriticality = Literal["OPTIONAL", "ESSENTIAL_FOR_SERVICE"]
RetentionConstraint = Literal["NONE_BEYOND_RULE4_AUDIT", "STATUTORY_RETENTION_HOLD"]
ConsentStatus = Literal[
    "NOT_GRANTED",
    "CONSENT_DENIED",
    "GRANTED",
    "WITHDRAWAL_REQUESTED",
    "WITHDRAWN",
    "NON_CONSENT_REQUESTED",
    "NON_CONSENT_INDICATED",
    "EXPIRED",
]
ProcessingStatus = Literal["NOT_STARTED", "ACTIVE", "PAUSED", "STOPPED"]
DeletionStatus = Literal[
    "NONE",
    "ELIGIBLE",
    "DELETION_REQUESTED",
    "DELETION_ACKNOWLEDGED",
    "SIMULATED_DELETED",
    "BLOCKED_BY_LEGAL_HOLD",
]
RetentionStatus = Literal[
    "NONE",
    "STATUTORY_AUDIT_7YR",
    "FIDUCIARY_LEGAL_HOLD",
    "EXPIRED_PURGE_ELIGIBLE",
]
WebhookStatus = Literal[
    "NOT_APPLICABLE",
    "PENDING",
    "DISPATCHED",
    "RETRYING",
    "ACKNOWLEDGED",
    "FAILED_DLQ",
]
RiskSeverity = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
ConsentAction = Literal[
    "GRANT",
    "DENY",
    "WITHDRAW",
    "INDICATE_NON_CONSENT",
    "REQUEST_CESSATION",
]
ReasonCode = Literal[
    "NO_LONGER_NEEDED",
    "PRIVACY_CONCERN",
    "EXCESSIVE_PROFILING",
    "PREFER_ALTERNATIVE",
    "OTHER",
]
UIClassification = Literal["Active (Required)", "Optional", "Legal Hold", "Risk Flag"]


class ErrorDetail(BaseModel):
    code: str
    message: str
    correlation_id: str | None = None
    details: dict[str, Any] | None = None


class ErrorEnvelope(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: str
    redis: str
    simulator_mode: Literal["SIMULATED_ONLY"] = "SIMULATED_ONLY"
    degraded_reasons: list[str] = Field(default_factory=list)
    prototype_disclaimer: str


class ReadinessResponse(BaseModel):
    ready: bool
    status: Literal["ready", "degraded", "not_ready"] = "ready"
    database: str
    redis: str
    worker_heartbeat: dict[str, Any] | None = None
    simulator: str
    ocr_masking_enabled: bool
    ai_dpa_verified: bool
    ai_circuit_state: Literal["CLOSED", "OPEN", "HALF_OPEN"] = "CLOSED"
    webhook_dlq_count: int = 0
    anchor_pending_count: int = 0
    anchor_failed_count: int = 0
    degraded_reasons: list[str] = Field(default_factory=list)
    environment: str


class SystemResilienceResponse(BaseModel):
    is_simulated_environment: Literal[True] = True
    checked_at: datetime
    api_status: Literal["ok", "degraded"]
    database: dict[str, Any]
    redis: dict[str, Any]
    worker: dict[str, Any]
    webhooks: dict[str, Any]
    simulators: list[dict[str, Any]]
    audit_anchoring: dict[str, Any]
    ai_provider: dict[str, Any]
    telemetry: dict[str, Any]
    degraded_reasons: list[str] = Field(default_factory=list)


class DemoLoginRequest(BaseModel):
    demo_profile: Literal["aarav_demo", "priya_demo"]
    preferred_lang: LanguageCode | None = None


class PreferencesPatchRequest(BaseModel):
    preferred_lang: LanguageCode


class CitizenSession(BaseModel):
    user_id: str
    display_alias: str
    preferred_lang: LanguageCode
    is_demo_user: bool
    csrf_token: str | None = None


class ScoreBreakdownItem(BaseModel):
    factor: str
    count: int
    delta: int


class PrivacyExposureIndex(BaseModel):
    index: int = Field(ge=0, le=100)
    scale_min: Literal[0] = 0
    scale_max: Literal[100] = 100
    direction: Literal["LOWER_IS_LESS_EXPOSURE"] = "LOWER_IS_LESS_EXPOSURE"
    is_regulatory_metric: Literal[False] = False
    methodology_note: str
    breakdown: list[ScoreBreakdownItem]


class DashboardFiduciaryCard(BaseModel):
    id: str
    slug: Literal["reliance", "best", "tata"]
    name: str
    category: str
    dpdp_score: int
    is_simulator: Literal[True] = True
    active_optional_count: int
    mandatory_count: int
    legal_hold_count: int
    risk_flag_count: int
    highest_risk_severity: RiskSeverity
    last_webhook_status: WebhookStatus


class PrototypeNotice(BaseModel):
    is_registered_consent_manager: Literal[False] = False
    fiduciary_integrations_mode: Literal["SIMULATED_ONLY"] = "SIMULATED_ONLY"


class DashboardSummary(BaseModel):
    connected_fiduciaries: int
    active_optional_consents: int
    mandatory_or_legal_hold_count: int
    risk_flag_count: int


class DashboardResponse(BaseModel):
    user_id: str
    preferred_lang: LanguageCode
    prototype_notice: PrototypeNotice = PrototypeNotice()
    privacy_exposure_index: PrivacyExposureIndex
    summary: DashboardSummary
    fiduciaries: list[DashboardFiduciaryCard]


class DataFlowNodeData(BaseModel):
    label: str
    status: str | None = None
    category: str | None = None
    processing_basis: ProcessingBasis | None = None


class DataFlowNode(BaseModel):
    id: str
    type: str | None = "default"
    position: dict[str, float]
    data: DataFlowNodeData


class DataFlowEdge(BaseModel):
    id: str
    source: str
    target: str
    label: str | None = None
    animated: bool = False


class LocalizedSummary(BaseModel):
    title: str
    bullets: list[str]
    withdrawal_consequence: str


class PurposeItem(BaseModel):
    purpose_id: str
    user_consent_id: str
    purpose_code: str
    data_type: str
    processing_basis: ProcessingBasis
    legitimate_use_subground: LegitimateUseSubground
    service_criticality: ServiceCriticality
    retention_constraint: RetentionConstraint
    notice_version_id: str | None = None
    is_mandatory: bool
    ui_classifications: list[UIClassification]
    risk_severity: RiskSeverity
    risk_reason_code: str | None = None
    consent_status: ConsentStatus
    processing_status: ProcessingStatus
    deletion_status: DeletionStatus
    retention_status: RetentionStatus
    legal_hold_reason: str | None = None
    legal_hold_basis: str | None = None
    legal_hold_expires_at: datetime | None = None
    last_webhook_status: WebhookStatus
    last_simulator_tx_ref: str | None = None
    localized_summary: LocalizedSummary


class FiduciaryDetailResponse(BaseModel):
    fiduciary: DashboardFiduciaryCard
    data_flow_graph: dict[str, list[Any]]
    purposes: list[PurposeItem]


class ConsentToggleRequest(BaseModel):
    purpose_id: str
    action: ConsentAction
    reason_code: ReasonCode | None = None

    @field_validator("purpose_id")
    @classmethod
    def _clean_pid(cls, value: str) -> str:
        val = value.strip()
        if len(val) < 8 or len(val) > 64:
            raise ValueError("Invalid purpose_id format")
        return val


class ConsentToggleResponse(BaseModel):
    user_consent_id: str
    correlation_id: str
    processing_basis: ProcessingBasis
    legitimate_use_subground: LegitimateUseSubground
    service_criticality: ServiceCriticality
    retention_constraint: RetentionConstraint
    notice_version_id: str | None = None
    consent_status: ConsentStatus
    processing_status: ProcessingStatus
    deletion_status: DeletionStatus
    retention_status: RetentionStatus
    webhook_delivery_status: WebhookStatus
    updated_privacy_exposure_index: int
    audit_event_id: str
    disclaimer: str


class DeletionRequestBody(BaseModel):
    purpose_id: str


class DeletionRequestResponse(BaseModel):
    user_consent_id: str
    correlation_id: str
    deletion_status: DeletionStatus
    webhook_delivery_status: WebhookStatus
    audit_event_id: str
    disclaimer: str


class NoticeRecord(BaseModel):
    notice_version_id: str
    fiduciary_slug: str
    purpose_code: str
    notice_version: str
    lang: LanguageCode
    title: str
    full_notice_text: str
    notice_payload_json: dict[str, Any] | None = None
    notice_sha256: str
    retention_until: datetime
    created_at: datetime


class ExtractedDataCategory(BaseModel):
    category: str
    necessity: Literal["MANDATORY_FOR_SERVICE", "OPTIONAL", "POTENTIALLY_EXCESSIVE"]
    evidence_quote: str


class DeclaredPurposeItem(BaseModel):
    purpose: str
    is_mandatory: bool
    evidence_quote: str


class NoticeIssue(BaseModel):
    issue_type: Literal[
        "BUNDLED_CONSENT",
        "PRE_TICKED_CHECKBOX",
        "EXCESSIVE_COLLECTION",
        "UNCLEAR_PURPOSE",
        "MISSING_WITHDRAWAL",
        "SUSPICIOUS_DARK_PATTERN",
    ]
    severity: RiskSeverity
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_quote: str
    interpretation: str
    recommendation_localized: str


class NoticeJsonAnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notice_text: str | None = Field(default=None, max_length=30000)
    output_lang: LanguageCode = "en"
    sample_preset: Literal[
        "telecom_signup_dark_patterns", "transit_app_excessive_gps"
    ] | None = None


class NoticeAnalysisResponse(BaseModel):
    analysis_id: str
    source_type: str
    provider_mode: str
    model_id: str
    provider_status_note: str | None = None
    output_lang: LanguageCode
    pii_redacted: bool
    redacted_entity_count: int
    prompt_injection_flagged: bool
    extracted_data_categories: list[ExtractedDataCategory]
    declared_purposes: list[DeclaredPurposeItem]
    preselected_consent_detected: bool = False
    bundled_consent_detected: bool = False
    excessive_collection_detected: bool = False
    detected_issues: list[NoticeIssue]
    overall_risk_score: int = Field(ge=0, le=100)
    requires_human_review: bool
    human_review_reason: str | None = None
    confidence_limitations: str = ""
    localized_plain_summary: str
    analysis_latency_ms: float | None = None
    token_usage: dict[str, int] | None = None
    reviewable_draft_card: dict[str, Any]
    mutated_consents: Literal[False] = False
    disclaimer: str
    created_at: datetime


class AIProviderHealthResponse(BaseModel):
    active_provider: Literal["synthetic", "gemini"]
    provider_mode: str
    external_provider_enabled: bool
    citizen_workflow_approved: bool
    live_gemini_eligible: bool
    status: Literal[
        "SYNTHETIC_DEMO_READY",
        "LIVE_READY",
        "POLICY_RESTRICTED",
        "CIRCUIT_OPEN",
        "DEGRADED",
        "UNCONFIGURED",
    ]
    blocking_reasons: list[str]
    model_id: str
    circuit_state: Literal["CLOSED", "OPEN", "HALF_OPEN"]
    ocr_masking_enabled: bool
    ai_dpa_verified: bool
    gemini_tier_mode: str
    terms_restriction_summary: str


class AuditTimelineItem(BaseModel):
    audit_event_id: str
    user_id: str
    user_chain_seq: int
    global_seq: int | None = None
    checkpoint_id: str | None = None
    checkpoint_seq: int | None = None
    anchor_status: str = "SIMULATED_LOCAL"
    external_worm_verified: bool = False
    fiduciary_slug: str
    user_consent_id: str | None = None
    transferee_fiduciary_slug: str | None = None
    correlation_id: str
    idempotency_key: str | None = None
    action: str
    processing_basis: ProcessingBasis
    legitimate_use_subground: LegitimateUseSubground
    service_criticality: ServiceCriticality
    retention_constraint: RetentionConstraint
    reason_code: str | None = None
    notice_version_id: str | None = None
    notice_snapshot_hash: str
    sharing_metadata: dict[str, Any] | None = None
    before_state: dict[str, Any] | None = None
    after_state: dict[str, Any]
    webhook_status: WebhookStatus
    simulator_tx_ref: str | None = None
    receipt_id: str | None = None
    receipt_key_id: str | None = None
    ed25519_signature: str | None = None
    event_hash: str
    prev_event_hash: str
    created_at: datetime


class AuditHistoryResponse(BaseModel):
    user_id: str
    total: int
    page: int
    items: list[AuditTimelineItem]


class AuditHashRoot(BaseModel):
    root_id: str
    anchor_scope: Literal["PER_USER", "GLOBAL_MERKLE"]
    checkpoint_seq: int | None = None
    max_user_chain_seq: int
    merkle_or_chain_root: str
    merkle_construction_version: str = "aether-merkle-v1"
    manifest_sha256: str | None = None
    prev_checkpoint_hash: str | None = None
    from_global_seq: int | None = None
    to_global_seq: int | None = None
    event_count: int
    ed25519_anchor_signature: str
    key_id: str
    external_anchor_ref: str | None = None
    anchor_mode: str = "SIMULATED_LOCAL"
    provider_name: str = "local_simulated"
    object_key: str | None = None
    object_generation: str | None = None
    retention_mode: str | None = None
    retention_expires_at: datetime | None = None
    external_worm_verified: bool = False
    worm_retention_verified: bool = False
    last_error_code: str | None = None
    anchored_at: datetime


class ReceiptVerificationResponse(BaseModel):
    receipt_id: str
    receipt_ref: str
    signature_valid: bool
    hash_chain_valid: bool
    anchor_verified: bool
    anchor_status: str = "SIMULATED_LOCAL"
    external_worm_verified: bool = False
    worm_retention_verified: bool = False
    verified_at: datetime
    scope_notice: str


class ChainVerificationResponse(BaseModel):
    user_id: str
    chain_valid: bool
    event_count: int
    latest_chain_seq: int
    latest_event_hash: str | None = None
    anchor_verified: bool
    anchor_status: str = "SIMULATED_LOCAL"
    external_worm_verified: bool = False
    worm_retention_verified: bool = False
    latest_root: AuditHashRoot | None = None
    verified_at: datetime
    scope_notice: str


class MerkleProofStep(BaseModel):
    position: Literal["left", "right"]
    sibling_hash: str


class MerkleProofBundle(BaseModel):
    audit_event_id: str
    checkpoint_id: str
    checkpoint_seq: int | None = None
    user_id: str
    user_chain_seq: int
    global_seq: int
    event_hash: str
    leaf_index: int
    total_leaves: int
    leaf_hash: str
    merkle_root: str
    merkle_construction_version: str
    proof_steps: list[MerkleProofStep]
    merkle_proof_valid: bool
    signature_valid: bool
    key_id: str
    public_key_b64: str
    signature_b64: str
    manifest: dict[str, Any] | None = None
    manifest_sha256: str | None = None
    anchor_status: str
    external_worm_verified: bool
    worm_retention_verified: bool
    provider_name: str
    bucket_name: str | None = None
    object_key: str | None = None
    object_generation: str | None = None
    retention_mode: str | None = None
    retention_expires_at: str | None = None
    external_anchor_ref: str | None = None


class AnchorCheckpointDetail(BaseModel):
    root_id: str
    checkpoint_seq: int | None = None
    merkle_root: str
    manifest_sha256: str | None = None
    prev_checkpoint_hash: str | None = None
    merkle_construction_version: str
    event_count: int
    from_global_seq: int | None = None
    to_global_seq: int | None = None
    key_id: str
    signature_b64: str
    manifest: dict[str, Any] | None = None
    delivery_id: str | None = None
    provider_name: str
    status: str
    bucket_name: str | None = None
    object_key: str | None = None
    object_generation: str | None = None
    retention_mode: str | None = None
    retention_expires_at: datetime | None = None
    attempt_count: int = 0
    max_attempts: int = 5
    last_error_code: str | None = None
    last_error_message: str | None = None
    external_worm_verified: bool = False
    worm_retention_verified: bool = False
    anchored_at: datetime
    verified_at: datetime | None = None


class AnchorVerifyResponse(BaseModel):
    checkpoint_id: str
    checkpoint_seq: int
    signature_valid: bool
    manifest_valid: bool
    chain_link_valid: bool
    external_object_verified: bool
    worm_retention_verified: bool
    anchor_status: str
    overall_verification_status: str
    failure_reason: str | None = None
    verified_at: datetime


class AnchorHealthResponse(BaseModel):
    provider_name: str
    environment: str
    region: str
    require_locked_retention: bool
    min_retention_days: int
    external_worm_configured: bool
    config_valid: bool
    validation_error: str | None = None
    active_key_id: str
    signer_trust_level: str
    latest_checkpoint_seq: int
    pending_count: int
    failed_count: int
    verified_external_count: int
    simulated_count: int


class AuditExportJson(BaseModel):
    export_version: str = "2.2.0"
    generated_at: datetime
    user_id: str
    display_alias: str
    is_simulated_environment: Literal[True] = True
    is_registered_consent_manager: Literal[False] = False
    what_this_proves: list[str]
    what_this_does_not_prove: list[str]
    receipt_public_keys: dict[str, str]
    signing_keys_metadata: dict[str, Any] = Field(default_factory=dict)
    anchor_proof: AuditHashRoot | None = None
    chain_verification: ChainVerificationResponse
    checkpoint_manifests: list[dict[str, Any]] = Field(default_factory=list)
    anchor_deliveries: list[dict[str, Any]] = Field(default_factory=list)
    merkle_proofs: dict[str, MerkleProofBundle] = Field(default_factory=dict)
    notices: dict[str, NoticeRecord]
    consents_snapshot: list[dict[str, Any]]
    audit_events: list[AuditTimelineItem]


class FiduciaryAckPayload(BaseModel):
    model_config = {"extra": "ignore"}

    event_type: Literal[
        "consent.acknowledged",
        "withdrawal.acknowledged",
        "non_consent.acknowledged",
        "processing.stopped",
        "deletion.acknowledged",
        "deletion.blocked_legal_hold",
    ]
    correlation_id: str
    fiduciary_slug: Literal["reliance", "best", "tata"]
    pairwise_subject_id: str | None = None
    purpose_code: str | None = None
    processing_basis: ProcessingBasis | None = None
    consent_id: str
    simulator_state: Literal["ACTIVE", "PAUSED", "DELETED", "LEGAL_HOLD_LOCKED"]
    simulator_tx_ref: str
    key_id: str
    is_simulated: Literal[True] = True
    acknowledged_at: datetime


class AdminLoginRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=8, max_length=128)


class AdminSession(BaseModel):
    operator_id: str
    username: str
    role: Literal["DPO_VIEWER", "AUDITOR", "ADMIN"]
    csrf_token: str | None = None


class FaultToggleRequest(BaseModel):
    force_503: bool | None = None
    force_429: bool | None = None
    retry_after_seconds: int | None = Field(default=None, ge=1, le=60)
    artificial_delay_ms: int | None = Field(default=None, ge=0, le=15000)
    force_bad_ack_sig: bool | None = None


class RotateKeyRequest(BaseModel):
    fiduciary_slug: Literal["reliance", "best", "tata"]
    direction: Literal["OUTBOUND", "INBOUND"]
    new_kid: str = Field(min_length=4, max_length=48)


class RevokeKeyRequest(BaseModel):
    revocation_reason: str = Field(min_length=3, max_length=120)
