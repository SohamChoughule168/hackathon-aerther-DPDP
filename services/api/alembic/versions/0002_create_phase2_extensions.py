"""Create Phase 2/2.1 extension tables and append-only immutability triggers

Revision ID: 0002_phase2_extensions
Revises: 0001_blueprint_core
Create Date: 2026-12-31 00:02:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_phase2_extensions"
down_revision: Union[str, None] = "0001_blueprint_core"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "consent_notices",
        sa.Column("notice_version_id", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("fiduciary_id", sa.String(length=36), nullable=False),
        sa.Column("purpose_code", sa.String(length=80), nullable=False),
        sa.Column("notice_version", sa.String(length=32), nullable=False),
        sa.Column("language_pack_i18n", JSON_TYPE, nullable=False),
        sa.Column("notice_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retention_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["fiduciary_id"], ["fiduciaries.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("fiduciary_id", "purpose_code", "notice_version", name="uq_notice_version"),
    )
    op.create_index("idx_consent_notices_retention", "consent_notices", ["retention_until"])

    # Attach foreign keys from core tables to versioned consent_notices
    with op.batch_alter_table("consent_purposes") as batch_op:
        batch_op.create_foreign_key(
            "fk_consent_purposes_notice",
            "consent_notices",
            ["default_notice_version_id"],
            ["notice_version_id"],
            ondelete="RESTRICT",
        )
    with op.batch_alter_table("user_consents") as batch_op:
        batch_op.create_foreign_key(
            "fk_user_consents_notice",
            "consent_notices",
            ["notice_version_id"],
            ["notice_version_id"],
            ondelete="RESTRICT",
        )
    with op.batch_alter_table("audit_events") as batch_op:
        batch_op.create_foreign_key(
            "fk_audit_events_notice",
            "consent_notices",
            ["notice_version_id"],
            ["notice_version_id"],
            ondelete="RESTRICT",
        )

    op.create_table(
        "consent_receipts",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("audit_event_id", sa.String(length=36), nullable=False, unique=True),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("fiduciary_id", sa.String(length=36), nullable=False),
        sa.Column("receipt_type", sa.String(length=32), nullable=False),
        sa.Column("payload_json", JSON_TYPE, nullable=False),
        sa.Column("payload_sha256", sa.String(length=64), nullable=False),
        sa.Column("signature_alg", sa.String(length=24), nullable=False, server_default="Ed25519"),
        sa.Column("key_id", sa.String(length=64), nullable=False),
        sa.Column("signature_b64", sa.Text(), nullable=False),
        sa.Column("anchor_status", sa.String(length=24), nullable=False, server_default="SIMULATED_LOCAL"),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["audit_event_id"], ["audit_events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["fiduciary_id"], ["fiduciaries.id"], ondelete="RESTRICT"),
    )

    op.create_table(
        "webhook_deliveries",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("correlation_id", sa.String(length=36), nullable=False, unique=True),
        sa.Column("audit_event_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("consent_id", sa.String(length=36), nullable=False),
        sa.Column("fiduciary_id", sa.String(length=36), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("target_url", sa.String(length=255), nullable=False),
        sa.Column("request_payload", JSON_TYPE, nullable=False),
        sa.Column("key_id", sa.String(length=64), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False, unique=True),
        sa.Column("nonce", sa.String(length=128), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="PENDING"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_http_status", sa.Integer(), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.Column("ack_payload", JSON_TYPE, nullable=True),
        sa.Column("ack_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["audit_event_id"], ["audit_events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["consent_id"], ["user_consents.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["fiduciary_id"], ["fiduciaries.id"], ondelete="RESTRICT"),
    )
    op.create_index("idx_webhook_deliveries_poll", "webhook_deliveries", ["status", "next_retry_at"])

    op.create_table(
        "notice_analyses",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("source_type", sa.String(length=24), nullable=False),
        sa.Column("input_sha256", sa.String(length=64), nullable=False),
        sa.Column("output_lang", sa.String(length=5), nullable=False, server_default="en"),
        sa.Column("provider_mode", sa.String(length=32), nullable=False),
        sa.Column("model_id", sa.String(length=64), nullable=False),
        sa.Column("extracted_findings", JSON_TYPE, nullable=False),
        sa.Column("overall_risk_level", sa.String(length=16), nullable=False),
        sa.Column("confidence_score", sa.Float(), nullable=False),
        sa.Column("confidence_notes", sa.Text(), nullable=False),
        sa.Column("prompt_injection_flagged", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("pii_redaction_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("action_state", sa.String(length=24), nullable=False, server_default="DRAFT_REVIEW_ONLY"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
    )

    op.create_table(
        "admin_operators",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=24), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("role IN ('DPO_VIEWER', 'AUDITOR', 'ADMIN')", name="ck_admin_role"),
    )

    op.create_table(
        "audit_hash_roots",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=True),
        sa.Column("root_scope", sa.String(length=32), nullable=False),
        sa.Column("from_chain_seq", sa.Integer(), nullable=False),
        sa.Column("to_chain_seq", sa.Integer(), nullable=False),
        sa.Column("root_hash", sa.String(length=64), nullable=False),
        sa.Column("event_count", sa.Integer(), nullable=False),
        sa.Column("key_id", sa.String(length=64), nullable=False),
        sa.Column("signature_b64", sa.Text(), nullable=False),
        sa.Column("anchor_uri", sa.String(length=255), nullable=False),
        sa.Column("anchor_mode", sa.String(length=24), nullable=False, server_default="SIMULATED_LOCAL"),
        sa.Column("anchored_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
    )
    op.create_index("idx_audit_hash_roots_user", "audit_hash_roots", ["user_id", "anchored_at"])

    op.create_table(
        "webhook_key_states",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("fiduciary_slug", sa.String(length=32), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("kid", sa.String(length=64), nullable=False, unique=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.CheckConstraint("direction IN ('OUTBOUND', 'INBOUND')", name="ck_key_direction"),
        sa.CheckConstraint("status IN ('ACTIVE', 'RETIRED_GRACE', 'REVOKED')", name="ck_key_status"),
    )
    op.create_index("idx_webhook_keys_slug_dir", "webhook_key_states", ["fiduciary_slug", "direction", "status"])

    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_append_only_mutation()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'Table % is append-only under DPDP Rule 4 immutability controls', TG_TABLE_NAME;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            "CREATE TRIGGER trg_audit_events_no_update BEFORE UPDATE ON audit_events FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();"
        )
        op.execute(
            "CREATE TRIGGER trg_audit_events_no_delete BEFORE DELETE ON audit_events FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();"
        )
        op.execute(
            "CREATE TRIGGER trg_consent_notices_no_update BEFORE UPDATE ON consent_notices FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();"
        )
        op.execute(
            "CREATE TRIGGER trg_consent_notices_no_delete BEFORE DELETE ON consent_notices FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();"
        )
        op.execute(
            """
            DO $$
            BEGIN
              IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aether_app') THEN
                GRANT SELECT, INSERT ON audit_events, consent_notices, consent_receipts, audit_hash_roots TO aether_app;
                GRANT SELECT, INSERT, UPDATE ON users, fiduciaries, consent_purposes, user_consents, webhook_deliveries, notice_analyses, admin_operators, webhook_key_states TO aether_app;
                REVOKE UPDATE, DELETE, TRUNCATE ON audit_events, consent_notices, consent_receipts, audit_hash_roots FROM aether_app;
              END IF;
              IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sim_app') THEN
                REVOKE ALL ON ALL TABLES IN SCHEMA public FROM sim_app;
                REVOKE ALL ON SCHEMA public FROM sim_app;
              END IF;
            END
            $$;
            """
        )
    elif dialect == "sqlite":
        op.execute(
            """
            CREATE TRIGGER trg_audit_events_no_update
            BEFORE UPDATE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit_events is append-only under DPDP Rule 4 immutability controls');
            END;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_audit_events_no_delete
            BEFORE DELETE ON audit_events
            BEGIN
                SELECT RAISE(ABORT, 'audit_events is append-only under DPDP Rule 4 immutability controls');
            END;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_consent_notices_no_update
            BEFORE UPDATE ON consent_notices
            BEGIN
                SELECT RAISE(ABORT, 'consent_notices is append-only under DPDP Rule 4 immutability controls');
            END;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_consent_notices_no_delete
            BEFORE DELETE ON consent_notices
            BEGIN
                SELECT RAISE(ABORT, 'consent_notices is append-only under DPDP Rule 4 immutability controls');
            END;
            """
        )


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_consent_notices_no_delete ON consent_notices;")
        op.execute("DROP TRIGGER IF EXISTS trg_consent_notices_no_update ON consent_notices;")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_no_delete ON audit_events;")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_no_update ON audit_events;")
        op.execute("DROP FUNCTION IF EXISTS prevent_append_only_mutation();")
    elif dialect == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_consent_notices_no_delete;")
        op.execute("DROP TRIGGER IF EXISTS trg_consent_notices_no_update;")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_no_delete;")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_events_no_update;")

    op.drop_index("idx_webhook_keys_slug_dir", table_name="webhook_key_states")
    op.drop_table("webhook_key_states")
    op.drop_index("idx_audit_hash_roots_user", table_name="audit_hash_roots")
    op.drop_table("audit_hash_roots")
    op.drop_table("admin_operators")
    op.drop_table("notice_analyses")
    op.drop_index("idx_webhook_deliveries_poll", table_name="webhook_deliveries")
    op.drop_table("webhook_deliveries")
    op.drop_table("consent_receipts")

    with op.batch_alter_table("audit_events") as batch_op:
        batch_op.drop_constraint("fk_audit_events_notice", type_="foreignkey")
    with op.batch_alter_table("user_consents") as batch_op:
        batch_op.drop_constraint("fk_user_consents_notice", type_="foreignkey")
    with op.batch_alter_table("consent_purposes") as batch_op:
        batch_op.drop_constraint("fk_consent_purposes_notice", type_="foreignkey")

    op.drop_index("idx_consent_notices_retention", table_name="consent_notices")
    op.drop_table("consent_notices")
