"""Create five blueprint core tables

Revision ID: 0001_blueprint_core
Revises:
Create Date: 2026-12-31 00:01:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_blueprint_core"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("phone_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("phone_pepper_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("preferred_lang", sa.String(length=5), nullable=False, server_default="en"),
        sa.Column("display_alias", sa.String(length=40), nullable=False, server_default="Demo Citizen"),
        sa.Column("is_demo_user", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("preferred_lang IN ('en', 'hi', 'mr')", name="ck_users_preferred_lang"),
    )

    op.create_table(
        "fiduciaries",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("slug", sa.String(length=32), nullable=False, unique=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("webhook_url", sa.String(length=255), nullable=False),
        sa.Column("dpdp_score", sa.Integer(), nullable=False, server_default="70"),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "consent_purposes",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("fiduciary_id", sa.String(length=36), nullable=False),
        sa.Column("purpose_code", sa.String(length=80), nullable=False),
        sa.Column("title_en", sa.String(length=160), nullable=False),
        sa.Column("title_hi", sa.String(length=160), nullable=False),
        sa.Column("title_mr", sa.String(length=160), nullable=False),
        sa.Column("data_type", JSON_TYPE, nullable=False),
        sa.Column("processing_basis", sa.String(length=32), nullable=False),
        sa.Column("legitimate_use_subground", sa.String(length=40), nullable=False, server_default="NONE"),
        sa.Column("service_criticality", sa.String(length=32), nullable=False, server_default="OPTIONAL"),
        sa.Column(
            "retention_constraint",
            sa.String(length=32),
            nullable=False,
            server_default="NONE_BEYOND_RULE4_AUDIT",
        ),
        sa.Column("is_mandatory", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("legal_hold_reason", sa.Text(), nullable=True),
        sa.Column("legal_hold_basis", sa.String(length=160), nullable=True),
        sa.Column("legal_hold_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("risk_level", sa.String(length=16), nullable=False, server_default="LOW"),
        sa.Column("plain_summary_i18n", JSON_TYPE, nullable=False),
        sa.Column("withdrawal_consequence_i18n", JSON_TYPE, nullable=False),
        sa.Column("default_notice_version_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["fiduciary_id"], ["fiduciaries.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("fiduciary_id", "purpose_code", name="uq_purpose_fiduciary_code"),
        sa.CheckConstraint("processing_basis IN ('CONSENT', 'LEGITIMATE_USE')", name="ck_purpose_basis"),
        sa.CheckConstraint(
            "legitimate_use_subground IN ('NONE', 'SEC_7A_VOLUNTARY', 'SEC_7B_SUBSIDY', 'SEC_7D_STATE_DISCLOSURE', 'SEC_7E_LEGAL_DUTY', 'SEC_7I_EMPLOYMENT')",
            name="ck_purpose_lu_subground",
        ),
        sa.CheckConstraint("service_criticality IN ('OPTIONAL', 'ESSENTIAL_FOR_SERVICE')", name="ck_purpose_criticality"),
        sa.CheckConstraint(
            "retention_constraint IN ('NONE_BEYOND_RULE4_AUDIT', 'STATUTORY_RETENTION_HOLD')",
            name="ck_purpose_retention_constraint",
        ),
        sa.CheckConstraint("risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')", name="ck_purpose_risk"),
    )

    op.create_table(
        "user_consents",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("purpose_id", sa.String(length=36), nullable=False),
        sa.Column("consent_status", sa.String(length=32), nullable=False, server_default="NOT_GRANTED"),
        sa.Column("processing_status", sa.String(length=24), nullable=False, server_default="NOT_STARTED"),
        sa.Column("deletion_status", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("retention_status", sa.String(length=32), nullable=False, server_default="NONE"),
        sa.Column("webhook_delivery_status", sa.String(length=24), nullable=False, server_default="NOT_APPLICABLE"),
        sa.Column("notice_version_id", sa.String(length=64), nullable=True),
        sa.Column("notice_snapshot", sa.Text(), nullable=True),
        sa.Column("notice_snapshot_hash", sa.String(length=64), nullable=True),
        sa.Column("reason_code", sa.String(length=40), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deletion_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["purpose_id"], ["consent_purposes.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("user_id", "purpose_id", name="uq_user_purpose_consent"),
    )
    op.create_index("idx_user_consents_user_status", "user_consents", ["user_id", "consent_status", "processing_status"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("fiduciary_id", sa.String(length=36), nullable=True),
        sa.Column("consent_id", sa.String(length=36), nullable=True),
        sa.Column("correlation_id", sa.String(length=36), nullable=False),
        sa.Column("actor_type", sa.String(length=24), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("prior_state", JSON_TYPE, nullable=True),
        sa.Column("new_state", JSON_TYPE, nullable=False),
        sa.Column("notice_version_id", sa.String(length=64), nullable=True),
        sa.Column("notice_snapshot_hash", sa.String(length=64), nullable=True),
        sa.Column("sharing_metadata", JSON_TYPE, nullable=True),
        sa.Column("webhook_status", sa.String(length=24), nullable=False, server_default="NOT_APPLICABLE"),
        sa.Column("user_chain_seq", sa.Integer(), nullable=False),
        sa.Column("prev_event_hash", sa.String(length=64), nullable=True),
        sa.Column("event_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["fiduciary_id"], ["fiduciaries.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["consent_id"], ["user_consents.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("user_id", "user_chain_seq", name="uq_audit_user_seq"),
        sa.UniqueConstraint("correlation_id", "action", name="uq_audit_corr_action"),
    )
    op.create_index("idx_audit_events_user_created", "audit_events", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("idx_audit_events_user_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("idx_user_consents_user_status", table_name="user_consents")
    op.drop_table("user_consents")
    op.drop_table("consent_purposes")
    op.drop_table("fiduciaries")
    op.drop_table("users")
