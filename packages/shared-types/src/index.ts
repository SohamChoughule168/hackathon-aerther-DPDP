/**
 * Canonical TypeScript contracts shared across apps/citizen-web and apps/admin-web.
 * Aligned strictly with docs/api/openapi.yaml (Phase 2.1). Zero secrets or PII types.
 */

export type LanguageCode = "en" | "hi" | "mr";

export type ProcessingBasis = "CONSENT" | "LEGITIMATE_USE";

export type LegitimateUseSubground =
  | "NONE"
  | "SEC_7A_VOLUNTARY"
  | "SEC_7B_SUBSIDY"
  | "SEC_7D_STATE_DISCLOSURE"
  | "SEC_7E_LEGAL_DUTY"
  | "SEC_7I_EMPLOYMENT";

export type ServiceCriticality = "OPTIONAL" | "ESSENTIAL_FOR_SERVICE";

export type RetentionConstraint = "NONE_BEYOND_RULE4_AUDIT" | "STATUTORY_RETENTION_HOLD";

export type ConsentStatus =
  | "NOT_GRANTED"
  | "CONSENT_DENIED"
  | "GRANTED"
  | "WITHDRAWAL_REQUESTED"
  | "WITHDRAWN"
  | "NON_CONSENT_REQUESTED"
  | "NON_CONSENT_INDICATED"
  | "EXPIRED";

export type ProcessingStatus = "NOT_STARTED" | "ACTIVE" | "PAUSED" | "STOPPED";

export type DeletionStatus =
  | "NONE"
  | "ELIGIBLE"
  | "DELETION_REQUESTED"
  | "DELETION_ACKNOWLEDGED"
  | "SIMULATED_DELETED"
  | "BLOCKED_BY_LEGAL_HOLD";

export type RetentionStatus =
  | "NONE"
  | "STATUTORY_AUDIT_7YR"
  | "FIDUCIARY_LEGAL_HOLD"
  | "EXPIRED_PURGE_ELIGIBLE";

export type WebhookStatus =
  | "NOT_APPLICABLE"
  | "PENDING"
  | "DISPATCHED"
  | "RETRYING"
  | "ACKNOWLEDGED"
  | "FAILED_DLQ";

export type RiskSeverity = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export type ConsentAction =
  | "GRANT"
  | "DENY"
  | "WITHDRAW"
  | "INDICATE_NON_CONSENT"
  | "REQUEST_CESSATION";

export type ReasonCode =
  | "NO_LONGER_NEEDED"
  | "PRIVACY_CONCERN"
  | "EXCESSIVE_PROFILING"
  | "PREFER_ALTERNATIVE"
  | "OTHER";

export type UIClassification = "Active (Required)" | "Optional" | "Legal Hold" | "Risk Flag";

export interface CitizenSession {
  user_id: string;
  display_alias: string;
  preferred_lang: LanguageCode;
  is_demo_user: boolean;
  csrf_token?: string;
}

export interface ScoreBreakdownItem {
  factor: string;
  count: number;
  delta: number;
}

export interface PrivacyExposureIndex {
  index: number;
  scale_min: 0;
  scale_max: 100;
  direction: "LOWER_IS_LESS_EXPOSURE";
  is_regulatory_metric: false;
  methodology_note: string;
  breakdown: ScoreBreakdownItem[];
}

export interface DashboardFiduciaryCard {
  id: string;
  slug: "reliance" | "best" | "tata";
  name: string;
  category: string;
  dpdp_score: number;
  is_simulator: true;
  active_optional_count: number;
  mandatory_count: number;
  legal_hold_count: number;
  risk_flag_count: number;
  highest_risk_severity: RiskSeverity;
  last_webhook_status: WebhookStatus;
}

export interface DashboardResponse {
  user_id: string;
  preferred_lang: LanguageCode;
  prototype_notice: {
    is_registered_consent_manager: false;
    fiduciary_integrations_mode: "SIMULATED_ONLY";
  };
  privacy_exposure_index: PrivacyExposureIndex;
  summary: {
    connected_fiduciaries: number;
    active_optional_consents: number;
    mandatory_or_legal_hold_count: number;
    risk_flag_count: number;
  };
  fiduciaries: DashboardFiduciaryCard[];
}

export interface NoticeRecord {
  notice_version_id: string;
  fiduciary_slug: "reliance" | "best" | "tata";
  purpose_code: string;
  notice_version: string;
  lang: LanguageCode;
  title: string;
  full_notice_text: string;
  notice_payload_json?: Record<string, unknown>;
  notice_sha256: string;
  retention_until: string;
  created_at: string;
}

export interface PurposeItem {
  purpose_id: string;
  user_consent_id: string;
  purpose_code: string;
  data_type: string;
  processing_basis: ProcessingBasis;
  legitimate_use_subground: LegitimateUseSubground;
  service_criticality: ServiceCriticality;
  retention_constraint: RetentionConstraint;
  notice_version_id: string | null;
  is_mandatory: boolean;
  ui_classifications: UIClassification[];
  risk_severity: RiskSeverity;
  risk_reason_code: string | null;
  consent_status: ConsentStatus;
  processing_status: ProcessingStatus;
  deletion_status: DeletionStatus;
  retention_status: RetentionStatus;
  legal_hold_reason: string | null;
  legal_hold_basis: string | null;
  legal_hold_expires_at: string | null;
  last_webhook_status: WebhookStatus;
  last_simulator_tx_ref?: string | null;
  localized_summary: {
    title: string;
    bullets: [string, string, string];
    withdrawal_consequence: string;
  };
}

export interface DataFlowNode {
  id: string;
  type?: string;
  position: { x: number; y: number };
  data: {
    label: string;
    status?: string;
    category?: string;
    processing_basis?: ProcessingBasis;
  };
}

export interface DataFlowEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  animated?: boolean;
}

export interface FiduciaryDetailResponse {
  fiduciary: DashboardFiduciaryCard;
  data_flow_graph: {
    nodes: DataFlowNode[];
    edges: DataFlowEdge[];
  };
  purposes: PurposeItem[];
}

export interface ConsentToggleResponse {
  user_consent_id: string;
  correlation_id: string;
  processing_basis: ProcessingBasis;
  legitimate_use_subground: LegitimateUseSubground;
  service_criticality: ServiceCriticality;
  retention_constraint: RetentionConstraint;
  notice_version_id: string | null;
  consent_status: ConsentStatus;
  processing_status: ProcessingStatus;
  deletion_status: DeletionStatus;
  retention_status: RetentionStatus;
  webhook_delivery_status: WebhookStatus;
  updated_privacy_exposure_index: number;
  audit_event_id: string;
  disclaimer: string;
}

export interface DeletionRequestResponse {
  user_consent_id: string;
  correlation_id: string;
  deletion_status: DeletionStatus;
  webhook_delivery_status: WebhookStatus;
  audit_event_id: string;
  disclaimer: string;
}

export interface NoticeIssue {
  issue_type:
    | "BUNDLED_CONSENT"
    | "PRE_TICKED_CHECKBOX"
    | "EXCESSIVE_COLLECTION"
    | "UNCLEAR_PURPOSE"
    | "MISSING_WITHDRAWAL"
    | "SUSPICIOUS_DARK_PATTERN";
  severity: RiskSeverity;
  confidence: number;
  evidence_quote: string;
  interpretation: string;
  recommendation_localized: string;
}

export interface NoticeAnalysisResponse {
  analysis_id: string;
  source_type?: string;
  provider_mode?: string;
  model_id?: string;
  provider_status_note?: string | null;
  output_lang: LanguageCode;
  pii_redacted: boolean;
  redacted_entity_count: number;
  prompt_injection_flagged: boolean;
  extracted_data_categories: Array<{
    category: string;
    necessity: "MANDATORY_FOR_SERVICE" | "OPTIONAL" | "POTENTIALLY_EXCESSIVE";
    evidence_quote: string;
  }>;
  declared_purposes: Array<{
    purpose: string;
    is_mandatory: boolean;
    evidence_quote: string;
  }>;
  preselected_consent_detected?: boolean;
  bundled_consent_detected?: boolean;
  excessive_collection_detected?: boolean;
  detected_issues: NoticeIssue[];
  overall_risk_score: number;
  requires_human_review: boolean;
  human_review_reason: string | null;
  confidence_limitations?: string;
  localized_plain_summary: string;
  analysis_latency_ms?: number | null;
  token_usage?: Record<string, number> | null;
  reviewable_draft_card: {
    status: "DRAFT_REVIEW_ONLY";
    suggested_actions: string[];
  };
  mutated_consents: false;
  disclaimer: string;
}

export interface AIProviderHealthResponse {
  active_provider: "synthetic" | "gemini";
  provider_mode: string;
  external_provider_enabled: boolean;
  citizen_workflow_approved: boolean;
  live_gemini_eligible: boolean;
  status:
    | "SYNTHETIC_DEMO_READY"
    | "LIVE_READY"
    | "POLICY_RESTRICTED"
    | "CIRCUIT_OPEN"
    | "DEGRADED"
    | "UNCONFIGURED";
  blocking_reasons: string[];
  model_id: string;
  circuit_state: "CLOSED" | "OPEN" | "HALF_OPEN";
  ocr_masking_enabled: boolean;
  ai_dpa_verified: boolean;
  gemini_tier_mode: string;
  terms_restriction_summary: string;
}

export interface AuditHashRoot {
  root_id: string;
  anchor_scope: "PER_USER" | "GLOBAL_MERKLE";
  checkpoint_seq?: number | null;
  max_user_chain_seq: number;
  merkle_or_chain_root: string;
  merkle_construction_version?: string;
  manifest_sha256?: string | null;
  prev_checkpoint_hash?: string | null;
  from_global_seq?: number | null;
  to_global_seq?: number | null;
  event_count: number;
  ed25519_anchor_signature: string;
  key_id: string;
  external_anchor_ref: string | null;
  anchor_mode?: string;
  provider_name?: string;
  object_key?: string | null;
  object_generation?: string | null;
  retention_mode?: string | null;
  retention_expires_at?: string | null;
  external_worm_verified?: boolean;
  worm_retention_verified?: boolean;
  last_error_code?: string | null;
  anchored_at: string;
}

export interface AuditTimelineItem {
  audit_event_id: string;
  user_id: string;
  user_chain_seq: number;
  global_seq?: number | null;
  checkpoint_id?: string | null;
  checkpoint_seq?: number | null;
  anchor_status?: string;
  external_worm_verified?: boolean;
  fiduciary_slug: string;
  user_consent_id: string;
  transferee_fiduciary_slug: string | null;
  correlation_id: string;
  idempotency_key: string;
  action: string;
  processing_basis: ProcessingBasis;
  legitimate_use_subground: LegitimateUseSubground;
  service_criticality: ServiceCriticality;
  retention_constraint: RetentionConstraint;
  reason_code: string | null;
  notice_version_id: string | null;
  notice_snapshot_hash: string;
  sharing_metadata: Record<string, unknown> | null;
  before_state: Record<string, unknown>;
  after_state: Record<string, unknown>;
  webhook_status: WebhookStatus;
  simulator_tx_ref: string | null;
  receipt_id: string | null;
  receipt_key_id: string | null;
  ed25519_signature: string | null;
  event_hash: string;
  prev_event_hash: string;
  created_at: string;
}

export interface AuditHistoryResponse {
  user_id: string;
  total: number;
  page: number;
  items: AuditTimelineItem[];
}

export interface ReceiptVerificationResponse {
  receipt_id: string;
  receipt_ref: string;
  signature_valid: boolean;
  hash_chain_valid: boolean;
  anchor_verified: boolean;
  anchor_status?: string;
  external_worm_verified?: boolean;
  worm_retention_verified?: boolean;
  verified_at: string;
  scope_notice: string;
}

export interface ChainVerificationResponse {
  user_id: string;
  chain_valid: boolean;
  event_count: number;
  latest_chain_seq: number;
  latest_event_hash: string | null;
  anchor_verified: boolean;
  anchor_status?: string;
  external_worm_verified?: boolean;
  worm_retention_verified?: boolean;
  latest_root: AuditHashRoot | null;
  verified_at: string;
  scope_notice: string;
}

export interface MerkleProofBundle {
  audit_event_id: string;
  checkpoint_id: string;
  checkpoint_seq: number | null;
  user_id: string;
  user_chain_seq: number;
  global_seq: number;
  event_hash: string;
  leaf_index: number;
  total_leaves: number;
  leaf_hash: string;
  merkle_root: string;
  merkle_construction_version: string;
  proof_steps: Array<{ position: "left" | "right"; sibling_hash: string }>;
  merkle_proof_valid: boolean;
  signature_valid: boolean;
  key_id: string;
  public_key_b64: string;
  signature_b64: string;
  manifest?: Record<string, unknown> | null;
  manifest_sha256?: string | null;
  anchor_status: string;
  external_worm_verified: boolean;
  worm_retention_verified: boolean;
  provider_name: string;
  bucket_name?: string | null;
  object_key?: string | null;
  object_generation?: string | null;
  retention_mode?: string | null;
  retention_expires_at?: string | null;
  external_anchor_ref?: string | null;
}

export interface AnchorHealthResponse {
  provider_name: string;
  environment: string;
  region: string;
  require_locked_retention: boolean;
  min_retention_days: number;
  external_worm_configured: boolean;
  config_valid: boolean;
  validation_error: string | null;
  active_key_id: string;
  signer_trust_level: string;
  latest_checkpoint_seq: number;
  pending_count: number;
  failed_count: number;
  verified_external_count: number;
  simulated_count: number;
}

export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    correlation_id?: string | null;
    details?: Record<string, unknown>;
  };
}
