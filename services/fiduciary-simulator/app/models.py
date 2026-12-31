from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, JSON, String, UniqueConstraint
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class SimBase(DeclarativeBase):
    pass


class SimulatorProcessingRecord(SimBase):
    __tablename__ = "simulator_processing_records"
    __table_args__ = (
        UniqueConstraint("tenant_slug", "pairwise_subject_id", "purpose_code", name="uq_sim_rec_tenant_subj_purpose"),
        CheckConstraint("state IN ('ACTIVE', 'PAUSED', 'DELETED', 'LEGAL_HOLD_LOCKED')", name="ck_sim_rec_state"),
        {"schema": "simulator"},
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_slug: Mapped[str] = mapped_column(String(32), nullable=False)
    pairwise_subject_id: Mapped[str] = mapped_column(String(128), nullable=False)
    purpose_code: Mapped[str] = mapped_column(String(64), nullable=False)
    consent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    is_legal_hold: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_tx_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class SimulatorIdempotencyKey(SimBase):
    __tablename__ = "simulator_idempotency_keys"
    __table_args__ = (
        UniqueConstraint("tenant_slug", "idempotency_key", name="uq_sim_idem_tenant_key"),
        {"schema": "simulator"},
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_slug: Mapped[str] = mapped_column(String(32), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


class SimulatorNonce(SimBase):
    __tablename__ = "simulator_nonces"
    __table_args__ = ({"schema": "simulator"},)

    webhook_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_slug: Mapped[str] = mapped_column(String(32), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SimulatorFaultConfig(SimBase):
    __tablename__ = "simulator_fault_configs"
    __table_args__ = ({"schema": "simulator"},)

    tenant_slug: Mapped[str] = mapped_column(String(32), primary_key=True)
    force_503: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    artificial_delay_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    force_bad_ack_sig: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    skip_async_callback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))


def build_sim_engine(db_url: str) -> AsyncEngine:
    kwargs: dict = {"future": True}
    if db_url.startswith("sqlite"):
        # SQLite does not support PG schemas natively; translate "simulator" cleanly to None.
        kwargs["execution_options"] = {"schema_translate_map": {"simulator": None}}
    return create_async_engine(db_url, **kwargs)


async def ensure_sim_tables(engine: AsyncEngine) -> None:
    if engine.dialect.name == "sqlite":
        async with engine.begin() as conn:
            await conn.run_sync(SimBase.metadata.create_all)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
