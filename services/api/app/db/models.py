"""SQLAlchemy 2.0 ORM models for the 5 blueprint core tables and 7 Phase 2/2.1 extensions."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, new_uuid_str, utc_now


JSON_TYPE = JSON().with_variant(JSONB(), "postgresql")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    phone_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    phone_pepper_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    preferred_lang: Mapped[str] = mapped_column(String(5), nullable=False, default="en")
    display_alias: Mapped[str] = mapped_column(String(40), nullable=False, default="Demo Citizen")
    is_demo_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        CheckConstraint("preferred_lang IN ('en', 'hi', 'mr')", name="ck_users_preferred_lang"),
    )


class Fiduciary(Base):
    __tablename__ = "fiduciaries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    slug: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    webhook_url: Mapped[str] = mapped_column(String(255), nullable=False)
    dpdp_score: Mapped[int] = mapped_column(Integer, nullable=False, default=70)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    purposes: Mapped[list["ConsentPurpose"]] = relationship(back_populates="fiduciary")


class ConsentNotice(Base):
    __tablename__ = "consent_notices"

    notice_version_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    fiduciary_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fiduciaries.id", ondelete="RESTRICT"), nullable=False
    )
    purpose_code: Mapped[str] = mapped_column(String(80), nullable=False)
    notice_version: Mapped[str] = mapped_column(String(32), nullable=False)
    language_pack_i18n: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    notice_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    retention_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("fiduciary_id", "purpose_code", "notice_version", name="uq_notice_version"),
        Index("idx_consent_notices_retention", "retention_until"),
    )


class ConsentPurpose(Base):
    __tablename__ = "consent_purposes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    fiduciary_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fiduciaries.id", ondelete="RESTRICT"), nullable=False
    )
    purpose_code: Mapped[str] = mapped_column(String(80), nullable=False)
    title_en: Mapped[str] = mapped_column(String(160), nullable=False)
    title_hi: Mapped[str] = mapped_column(String(160), nullable=False)
    title_mr: Mapped[str] = mapped_column(String(160), nullable=False)
    data_type: Mapped[list[str]] = mapped_column(JSON_TYPE, nullable=False)
    processing_basis: Mapped[str] = mapped_column(String(32), nullable=False)
    legitimate_use_subground: Mapped[str] = mapped_column(String(40), nullable=False, default="NONE")
    service_criticality: Mapped[str] = mapped_column(String(32), nullable=False, default="OPTIONAL")
    retention_constraint: Mapped[str] = mapped_column(
        String(32), nullable=False, default="NONE_BEYOND_RULE4_AUDIT"
    )
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    legal_hold_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    legal_hold_basis: Mapped[str | None] = mapped_column(String(160), nullable=True)
    legal_hold_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="LOW")
    plain_summary_i18n: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    withdrawal_consequence_i18n: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    default_notice_version_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("consent_notices.notice_version_id", ondelete="RESTRICT"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    fiduciary: Mapped["Fiduciary"] = relationship(back_populates="purposes")

    __table_args__ = (
        UniqueConstraint("fiduciary_id", "purpose_code", name="uq_purpose_fiduciary_code"),
        CheckConstraint("processing_basis IN ('CONSENT', 'LEGITIMATE_USE')", name="ck_purpose_basis"),
        CheckConstraint(
            "legitimate_use_subground IN ('NONE', 'SEC_7A_VOLUNTARY', 'SEC_7B_SUBSIDY', 'SEC_7D_STATE_DISCLOSURE', 'SEC_7E_LEGAL_DUTY', 'SEC_7I_EMPLOYMENT')",
            name="ck_purpose_lu_subground",
        ),
        CheckConstraint(
            "service_criticality IN ('OPTIONAL', 'ESSENTIAL_FOR_SERVICE')",
            name="ck_purpose_criticality",
        ),
        CheckConstraint(
            "retention_constraint IN ('NONE_BEYOND_RULE4_AUDIT', 'STATUTORY_RETENTION_HOLD')",
            name="ck_purpose_retention_constraint",
        ),
        CheckConstraint("risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name="ck_purpose_risk"),
    )


class UserConsent(Base):
    __tablename__ = "user_consents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    purpose_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("consent_purposes.id", ondelete="RESTRICT"), nullable=False
    )
    consent_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NOT_GRANTED")
    processing_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NOT_STARTED")
    deletion_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    retention_status: Mapped[str] = mapped_column(String(32), nullable=False, default="NONE")
    webhook_delivery_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NOT_APPLICABLE")
    notice_version_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("consent_notices.notice_version_id", ondelete="RESTRICT"), nullable=True
    )
    notice_snapshot: Mapped[str | None] = mapped_column(Text, nullable=True)
    notice_snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    granted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    deletion_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    purpose: Mapped["ConsentPurpose"] = relationship()

    __table_args__ = (
        UniqueConstraint("user_id", "purpose_id", name="uq_user_purpose_consent"),
        Index("idx_user_consents_user_status", "user_id", "consent_status", "processing_status"),
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    fiduciary_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("fiduciaries.id", ondelete="RESTRICT"), nullable=True
    )
    consent_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("user_consents.id", ondelete="RESTRICT"), nullable=True
    )
    correlation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_type: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    prior_state: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    new_state: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    notice_version_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("consent_notices.notice_version_id", ondelete="RESTRICT"), nullable=True
    )
    notice_snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sharing_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    webhook_status: Mapped[str] = mapped_column(String(24), nullable=False, default="NOT_APPLICABLE")
    user_chain_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    prev_event_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("user_id", "user_chain_seq", name="uq_audit_user_seq"),
        UniqueConstraint("correlation_id", "action", name="uq_audit_corr_action"),
        Index("idx_audit_events_user_created", "user_id", "created_at"),
    )


class ConsentReceipt(Base):
    __tablename__ = "consent_receipts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    audit_event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audit_events.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    fiduciary_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fiduciaries.id", ondelete="RESTRICT"), nullable=False
    )
    receipt_type: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    payload_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_alg: Mapped[str] = mapped_column(String(24), nullable=False, default="Ed25519")
    key_id: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_b64: Mapped[str] = mapped_column(Text, nullable=False)
    anchor_status: Mapped[str] = mapped_column(String(24), nullable=False, default="SIMULATED_LOCAL")
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    correlation_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    audit_event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audit_events.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    consent_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_consents.id", ondelete="RESTRICT"), nullable=False
    )
    fiduciary_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("fiduciaries.id", ondelete="RESTRICT"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    target_url: Mapped[str] = mapped_column(String(255), nullable=False)
    request_payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    key_id: Mapped[str] = mapped_column(String(64), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    nonce: Mapped[str] = mapped_column(String(128), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="PENDING")
    next_retry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    last_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ack_payload: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    ack_received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (Index("idx_webhook_deliveries_poll", "status", "next_retry_at"),)


class NoticeAnalysis(Base):
    __tablename__ = "notice_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(24), nullable=False)
    input_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    output_lang: Mapped[str] = mapped_column(String(5), nullable=False, default="en")
    provider_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    model_id: Mapped[str] = mapped_column(String(64), nullable=False)
    extracted_findings: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, nullable=False)
    overall_risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    confidence_notes: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_injection_flagged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pii_redaction_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    action_state: Mapped[str] = mapped_column(String(24), nullable=False, default="DRAFT_REVIEW_ONLY")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class AdminOperator(Base):
    __tablename__ = "admin_operators"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("role IN ('DPO_VIEWER', 'AUDITOR', 'ADMIN')", name="ck_admin_role"),
    )


class AuditHashRoot(Base):
    __tablename__ = "audit_hash_roots"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True
    )
    root_scope: Mapped[str] = mapped_column(String(32), nullable=False)
    from_chain_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    to_chain_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    root_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    event_count: Mapped[int] = mapped_column(Integer, nullable=False)
    key_id: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_b64: Mapped[str] = mapped_column(Text, nullable=False)
    anchor_uri: Mapped[str] = mapped_column(String(255), nullable=False)
    anchor_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="SIMULATED_LOCAL")
    checkpoint_seq: Mapped[int | None] = mapped_column(Integer, unique=True, nullable=True)
    prev_checkpoint_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    manifest_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    merkle_construction_version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="aether-merkle-v1"
    )
    manifest_json: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    from_global_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    to_global_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retention_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anchored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (
        Index("idx_audit_hash_roots_user", "user_id", "anchored_at"),
        Index("idx_audit_hash_roots_seq", "checkpoint_seq"),
    )


class AuditChainState(Base):
    __tablename__ = "audit_chain_state"

    id: Mapped[str] = mapped_column(String(24), primary_key=True, default="global")
    last_checkpoint_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_checkpoint_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_global_seq: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)


class AuditCheckpointLeaf(Base):
    __tablename__ = "audit_checkpoint_leaves"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    root_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audit_hash_roots.id", ondelete="RESTRICT"), nullable=False
    )
    audit_event_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audit_events.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    user_chain_seq: Mapped[int] = mapped_column(Integer, nullable=False)
    global_seq: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    leaf_index: Mapped[int] = mapped_column(Integer, nullable=False)
    leaf_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    __table_args__ = (
        UniqueConstraint("root_id", "leaf_index", name="uq_checkpoint_leaf_index"),
        Index("idx_checkpoint_leaves_user", "user_id", "global_seq"),
    )


class AuditAnchorDelivery(Base):
    __tablename__ = "audit_anchor_deliveries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    root_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("audit_hash_roots.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    checkpoint_seq: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    provider_name: Mapped[str] = mapped_column(String(32), nullable=False, default="local_simulated")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SIMULATED_LOCAL")
    bucket_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    object_key: Mapped[str | None] = mapped_column(String(255), nullable=True)
    object_generation: Mapped[str | None] = mapped_column(String(64), nullable=True)
    object_metageneration: Mapped[str | None] = mapped_column(String(32), nullable=True)
    retention_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    retention_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    next_retry_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    last_http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE, nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    __table_args__ = (
        CheckConstraint(
            "status IN ('SIMULATED_LOCAL', 'EXTERNAL_WORM_PENDING', 'EXTERNAL_WORM_CLAIMED', 'EXTERNAL_WORM_VERIFIED', 'ANCHOR_FAILED', 'ANCHOR_VERIFICATION_FAILED')",
            name="ck_anchor_delivery_status",
        ),
        Index("idx_anchor_deliveries_poll", "status", "next_retry_at"),
    )


class AuditSigningKey(Base):
    __tablename__ = "audit_signing_keys"

    kid: Mapped[str] = mapped_column(String(64), primary_key=True)
    algorithm: Mapped[str] = mapped_column(String(24), nullable=False, default="Ed25519")
    public_key_b64: Mapped[str] = mapped_column(Text, nullable=False)
    signer_type: Mapped[str] = mapped_column(String(32), nullable=False, default="LOCAL_ED25519_SOFTWARE")
    trust_level: Mapped[str] = mapped_column(String(48), nullable=False, default="ENV_MANAGED_ED25519")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    valid_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('ACTIVE', 'RETIRED_VERIFY_ONLY', 'REVOKED')",
            name="ck_audit_signing_key_status",
        ),
    )


class WebhookKeyState(Base):
    __tablename__ = "webhook_key_states"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid_str)
    fiduciary_slug: Mapped[str] = mapped_column(String(32), nullable=False)
    direction: Mapped[str] = mapped_column(String(16), nullable=False)
    kid: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="ACTIVE")
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revocation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("direction IN ('OUTBOUND', 'INBOUND')", name="ck_key_direction"),
        CheckConstraint("status IN ('ACTIVE', 'RETIRED_GRACE', 'REVOKED')", name="ck_key_status"),
        Index("idx_webhook_keys_slug_dir", "fiduciary_slug", "direction", "status"),
    )
