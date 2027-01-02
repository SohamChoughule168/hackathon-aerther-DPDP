"""Add Phase 5B Merkle checkpointing, async external WORM anchor queue, and public key registry

Revision ID: 0004_phase5b_external_anchoring
Revises: 0003_simulator_schema
Create Date: 2027-01-02 00:04:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004_phase5b_external_anchoring"
down_revision: Union[str, None] = "0003_simulator_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        # Allow adding nullable Phase 5B metadata columns cleanly without modifying existing rows
        pass

    with op.batch_alter_table("audit_hash_roots") as batch_op:
        batch_op.alter_column(
            "anchor_mode",
            existing_type=sa.String(length=24),
            type_=sa.String(length=32),
            existing_nullable=False,
        )
        batch_op.add_column(sa.Column("checkpoint_seq", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("prev_checkpoint_hash", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("manifest_sha256", sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column(
                "merkle_construction_version",
                sa.String(length=32),
                nullable=False,
                server_default="aether-merkle-v1",
            )
        )
        batch_op.add_column(sa.Column("manifest_json", JSON_TYPE, nullable=True))
        batch_op.add_column(sa.Column("from_global_seq", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("to_global_seq", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("retention_mode", sa.String(length=32), nullable=True))
        batch_op.add_column(sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.create_unique_constraint("uq_audit_hash_roots_seq", ["checkpoint_seq"])

    op.create_index("idx_audit_hash_roots_seq", "audit_hash_roots", ["checkpoint_seq"])

    op.create_table(
        "audit_chain_state",
        sa.Column("id", sa.String(length=24), primary_key=True, nullable=False),
        sa.Column("last_checkpoint_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_checkpoint_hash", sa.String(length=64), nullable=True),
        sa.Column("last_global_seq", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "audit_checkpoint_leaves",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("root_id", sa.String(length=36), nullable=False),
        sa.Column("audit_event_id", sa.String(length=36), nullable=False, unique=True),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("user_chain_seq", sa.Integer(), nullable=False),
        sa.Column("global_seq", sa.Integer(), nullable=False, unique=True),
        sa.Column("leaf_index", sa.Integer(), nullable=False),
        sa.Column("leaf_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["root_id"], ["audit_hash_roots.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["audit_event_id"], ["audit_events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.UniqueConstraint("root_id", "leaf_index", name="uq_checkpoint_leaf_index"),
    )
    op.create_index(
        "idx_checkpoint_leaves_user", "audit_checkpoint_leaves", ["user_id", "global_seq"]
    )

    op.create_table(
        "audit_anchor_deliveries",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("root_id", sa.String(length=36), nullable=False, unique=True),
        sa.Column("checkpoint_seq", sa.Integer(), nullable=False, unique=True),
        sa.Column("provider_name", sa.String(length=32), nullable=False, server_default="local_simulated"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="SIMULATED_LOCAL"),
        sa.Column("bucket_name", sa.String(length=128), nullable=True),
        sa.Column("object_key", sa.String(length=255), nullable=True),
        sa.Column("object_generation", sa.String(length=64), nullable=True),
        sa.Column("object_metageneration", sa.String(length=32), nullable=True),
        sa.Column("retention_mode", sa.String(length=32), nullable=True),
        sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("next_retry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_http_status", sa.Integer(), nullable=True),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        sa.Column("last_error_message", sa.Text(), nullable=True),
        sa.Column("provider_metadata", JSON_TYPE, nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["root_id"], ["audit_hash_roots.id"], ondelete="RESTRICT"),
        sa.CheckConstraint(
            "status IN ('SIMULATED_LOCAL', 'EXTERNAL_WORM_PENDING', 'EXTERNAL_WORM_CLAIMED', 'EXTERNAL_WORM_VERIFIED', 'ANCHOR_FAILED', 'ANCHOR_VERIFICATION_FAILED')",
            name="ck_anchor_delivery_status",
        ),
    )
    op.create_index(
        "idx_anchor_deliveries_poll", "audit_anchor_deliveries", ["status", "next_retry_at"]
    )

    op.create_table(
        "audit_signing_keys",
        sa.Column("kid", sa.String(length=64), primary_key=True, nullable=False),
        sa.Column("algorithm", sa.String(length=24), nullable=False, server_default="Ed25519"),
        sa.Column("public_key_b64", sa.Text(), nullable=False),
        sa.Column(
            "signer_type", sa.String(length=32), nullable=False, server_default="LOCAL_ED25519_SOFTWARE"
        ),
        sa.Column(
            "trust_level", sa.String(length=48), nullable=False, server_default="ENV_MANAGED_ED25519"
        ),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retired_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revocation_reason", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'RETIRED_VERIFY_ONLY', 'REVOKED')",
            name="ck_audit_signing_key_status",
        ),
    )

    if dialect == "postgresql":
        op.execute(
            "CREATE TRIGGER trg_audit_checkpoint_leaves_no_update BEFORE UPDATE ON audit_checkpoint_leaves FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();"
        )
        op.execute(
            "CREATE TRIGGER trg_audit_checkpoint_leaves_no_delete BEFORE DELETE ON audit_checkpoint_leaves FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation();"
        )
        op.execute(
            """
            DO $$
            BEGIN
              IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aether_app') THEN
                GRANT SELECT, INSERT ON audit_checkpoint_leaves TO aether_app;
                REVOKE UPDATE, DELETE, TRUNCATE ON audit_checkpoint_leaves FROM aether_app;
                GRANT SELECT, INSERT, UPDATE ON audit_chain_state, audit_anchor_deliveries, audit_signing_keys TO aether_app;
                REVOKE DELETE, TRUNCATE ON audit_chain_state, audit_anchor_deliveries, audit_signing_keys FROM aether_app;
              END IF;
              IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sim_app') THEN
                REVOKE ALL ON audit_checkpoint_leaves, audit_chain_state, audit_anchor_deliveries, audit_signing_keys FROM sim_app;
              END IF;
            END
            $$;
            """
        )
    elif dialect == "sqlite":
        op.execute(
            """
            CREATE TRIGGER trg_audit_checkpoint_leaves_no_update
            BEFORE UPDATE ON audit_checkpoint_leaves
            BEGIN
                SELECT RAISE(ABORT, 'audit_checkpoint_leaves is append-only under DPDP Rule 4 immutability controls');
            END;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_audit_checkpoint_leaves_no_delete
            BEFORE DELETE ON audit_checkpoint_leaves
            BEGIN
                SELECT RAISE(ABORT, 'audit_checkpoint_leaves is append-only under DPDP Rule 4 immutability controls');
            END;
            """
        )


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_audit_checkpoint_leaves_no_delete ON audit_checkpoint_leaves;")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_checkpoint_leaves_no_update ON audit_checkpoint_leaves;")
    elif dialect == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_audit_checkpoint_leaves_no_delete;")
        op.execute("DROP TRIGGER IF EXISTS trg_audit_checkpoint_leaves_no_update;")

    op.drop_table("audit_signing_keys")
    op.drop_index("idx_anchor_deliveries_poll", table_name="audit_anchor_deliveries")
    op.drop_table("audit_anchor_deliveries")
    op.drop_index("idx_checkpoint_leaves_user", table_name="audit_checkpoint_leaves")
    op.drop_table("audit_checkpoint_leaves")
    op.drop_table("audit_chain_state")
    op.drop_index("idx_audit_hash_roots_seq", table_name="audit_hash_roots")

    with op.batch_alter_table("audit_hash_roots") as batch_op:
        batch_op.drop_constraint("uq_audit_hash_roots_seq", type_="unique")
        batch_op.drop_column("retention_expires_at")
        batch_op.drop_column("retention_mode")
        batch_op.drop_column("to_global_seq")
        batch_op.drop_column("from_global_seq")
        batch_op.drop_column("manifest_json")
        batch_op.drop_column("merkle_construction_version")
        batch_op.drop_column("manifest_sha256")
        batch_op.drop_column("prev_checkpoint_hash")
        batch_op.drop_column("checkpoint_seq")
        batch_op.alter_column(
            "anchor_mode",
            existing_type=sa.String(length=32),
            type_=sa.String(length=24),
            existing_nullable=False,
        )
