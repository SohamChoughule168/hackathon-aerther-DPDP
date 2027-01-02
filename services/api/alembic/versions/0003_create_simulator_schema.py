"""Create isolated simulator schema tables

Revision ID: 0003_simulator_schema
Revises: 0002_phase2_extensions
Create Date: 2026-12-31 00:03:00
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_simulator_schema"
down_revision: Union[str, None] = "0002_phase2_extensions"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    sim_schema: str | None = "simulator" if dialect == "postgresql" else None
    if dialect == "postgresql":
        op.execute("CREATE SCHEMA IF NOT EXISTS simulator;")

    op.create_table(
        "simulator_processing_records",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("tenant_slug", sa.String(length=32), nullable=False),
        sa.Column("pairwise_subject_id", sa.String(length=128), nullable=False),
        sa.Column("purpose_code", sa.String(length=64), nullable=False),
        sa.Column("consent_id", sa.String(length=36), nullable=False),
        sa.Column("state", sa.String(length=32), nullable=False, server_default="ACTIVE"),
        sa.Column("is_legal_hold", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("last_tx_ref", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_slug", "pairwise_subject_id", "purpose_code", name="uq_sim_rec_tenant_subj_purpose"),
        sa.CheckConstraint("state IN ('ACTIVE', 'PAUSED', 'DELETED', 'LEGAL_HOLD_LOCKED')", name="ck_sim_rec_state"),
        schema=sim_schema,
    )

    op.create_table(
        "simulator_idempotency_keys",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("tenant_slug", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_body", JSON_TYPE, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("tenant_slug", "idempotency_key", name="uq_sim_idem_tenant_key"),
        schema=sim_schema,
    )

    op.create_table(
        "simulator_nonces",
        sa.Column("webhook_id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("tenant_slug", sa.String(length=32), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        schema=sim_schema,
    )

    op.create_table(
        "simulator_fault_configs",
        sa.Column("tenant_slug", sa.String(length=32), primary_key=True, nullable=False),
        sa.Column("force_503", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("artificial_delay_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("force_bad_ack_sig", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("skip_async_callback", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema=sim_schema,
    )

    if dialect == "postgresql":
        op.execute(
            """
            DO $$
            BEGIN
              IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'sim_app') THEN
                GRANT USAGE, CREATE ON SCHEMA simulator TO sim_app;
                GRANT ALL ON ALL TABLES IN SCHEMA simulator TO sim_app;
                REVOKE ALL ON ALL TABLES IN SCHEMA public FROM sim_app;
              END IF;
              IF EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'aether_app') THEN
                REVOKE ALL ON SCHEMA simulator FROM aether_app;
                REVOKE ALL ON ALL TABLES IN SCHEMA simulator FROM aether_app;
              END IF;
            END
            $$;
            """
        )


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    sim_schema: str | None = "simulator" if dialect == "postgresql" else None
    op.drop_table("simulator_fault_configs", schema=sim_schema)
    op.drop_table("simulator_nonces", schema=sim_schema)
    op.drop_table("simulator_idempotency_keys", schema=sim_schema)
    op.drop_table("simulator_processing_records", schema=sim_schema)
    if dialect == "postgresql":
        op.execute("DROP SCHEMA IF EXISTS simulator CASCADE;")
