"""PostgreSQL 16 integration tests: role isolation, triggers, migrations, and concurrent SKIP LOCKED outbox.

Executed actively whenever POSTGRES_INTEGRATION_URL (owner psycopg URL) is provided (e.g., GitHub Actions CI & Docker).
Skipped explicitly with a clear reason on workstations lacking a PostgreSQL 16 server.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.base import utc_now
from app.db.models import WebhookDelivery
from app.db.seed import AARAV_ID, FIDUCIARY_IDS, seed_demo_data
from app.db.session import DatabaseManager
from app.modules.audit.service import anchor_user_hash_root, append_audit_event, verify_user_audit_chain
from app.modules.webhooks.service import claim_due_deliveries


REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "services" / "api"

PG_OWNER_URL = os.environ.get("POSTGRES_INTEGRATION_URL", "")
PG_APP_URL = os.environ.get("POSTGRES_APP_INTEGRATION_URL", "")
PG_SIM_URL = os.environ.get("POSTGRES_SIM_INTEGRATION_URL", "")

requires_postgres = pytest.mark.skipif(
    not (PG_OWNER_URL and PG_APP_URL and PG_SIM_URL),
    reason="PostgreSQL 16 server not configured (set POSTGRES_*_INTEGRATION_URL env vars).",
)


@requires_postgres
def test_postgres16_alembic_migrations_and_role_privileges(tmp_path: Path):
    env = dict(os.environ)
    env["ALEMBIC_DATABASE_URL"] = PG_OWNER_URL
    alembic_bin = Path(sys.executable).parent / "alembic"
    if not alembic_bin.exists():
        alembic_bin = Path(sys.executable).parent / "alembic.exe"

    for cmd in (
        [str(alembic_bin), "downgrade", "base"],
        [str(alembic_bin), "upgrade", "head"],
        [str(alembic_bin), "downgrade", "-1"],
        [str(alembic_bin), "upgrade", "head"],
    ):
        res = subprocess.run(cmd, cwd=str(API_DIR), env=env, capture_output=True, text=True)
        assert res.returncode == 0, f"Alembic {cmd} failed: {res.stderr}"


@requires_postgres
@pytest.mark.asyncio
async def test_postgres16_role_isolation_triggers_and_concurrent_skip_locked(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEMO_MODE_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", PG_APP_URL)
    monkeypatch.setenv("REDIS_MEMORY_FALLBACK", "true")
    get_settings.cache_clear()
    settings = get_settings()

    mgr = DatabaseManager(settings)
    sim_engine = create_async_engine(PG_SIM_URL)
    try:
        async with mgr.session_factory() as session:
            await seed_demo_data(session, settings)

            # 1. Verify aether_app cannot UPDATE/DELETE append-only audit_events or consent_notices
            with pytest.raises(DBAPIError):
                await session.execute(text("UPDATE audit_events SET action = 'FORGED'"))
                await session.commit()
            await session.rollback()

            with pytest.raises(DBAPIError):
                await session.execute(text("DELETE FROM consent_notices"))
                await session.commit()
            await session.rollback()

            with pytest.raises(DBAPIError):
                await session.execute(text("UPDATE audit_checkpoint_leaves SET leaf_index = 99"))
                await session.commit()
            await session.rollback()

            # 2. Verify aether_app cannot read or write simulator schema
            with pytest.raises((DBAPIError, ProgrammingError)):
                await session.execute(text("SELECT * FROM simulator.simulator_processing_records"))
            await session.rollback()

        # 3. Verify sim_app cannot read citizen core tables or Phase 5B tables in public schema
        async with AsyncSession(sim_engine) as sim_sess:
            with pytest.raises((DBAPIError, ProgrammingError)):
                await sim_sess.execute(text("SELECT id, phone_hash FROM public.users"))
            await sim_sess.rollback()
            with pytest.raises((DBAPIError, ProgrammingError)):
                await sim_sess.execute(text("SELECT id FROM public.audit_anchor_deliveries"))
            await sim_sess.rollback()

        # 4. Transaction rollback preserves audit chain & state
        async with mgr.session_factory() as session:
            before_count = (await session.execute(text("SELECT count(*) FROM audit_events"))).scalar_one()
            try:
                await session.execute(text("UPDATE users SET display_alias = 'RollbackTest' WHERE id = :id"), {"id": AARAV_ID})
                raise RuntimeError("Simulated mid-transaction failure")
            except RuntimeError:
                await session.rollback()
            after_count = (await session.execute(text("SELECT count(*) FROM audit_events"))).scalar_one()
            alias = (await session.execute(text("SELECT display_alias FROM users WHERE id = :id"), {"id": AARAV_ID})).scalar_one()
            assert before_count == after_count
            assert alias == "Aarav (Demo)"

        # 4b. Verify append_audit_event + verify_user_audit_chain + anchor_user_hash_root work under least-privilege aether_app
        async with mgr.session_factory() as session:
            app_ev, _ = await append_audit_event(
                session,
                settings=settings,
                user_id=AARAV_ID,
                fiduciary_id=FIDUCIARY_IDS["reliance"],
                consent_id=None,
                correlation_id=str(uuid.uuid4()),
                actor_type="CITIZEN",
                actor_id=AARAV_ID,
                action="PG_ROLE_APPEND_TEST",
                prior_state=None,
                new_state={"verified": True},
                notice_version_id="44444444-4444-4444-8444-444444444402",
                notice_snapshot_hash="hash",
                webhook_status="NOT_APPLICABLE",
            )
            await anchor_user_hash_root(session, settings=settings, user_id=AARAV_ID)
            await session.commit()
            chain_ok, events, root_ok, _ = await verify_user_audit_chain(
                session, settings=settings, user_id=AARAV_ID
            )
            assert chain_ok is True
            assert root_ok is True
            assert any(e.id == app_ev.id for e in events)

        # 5. Concurrent SKIP LOCKED worker claim verification across 4 queued outbox items
        async with mgr.session_factory() as session:
            now = utc_now()
            rel_fid = (await session.execute(text("SELECT id FROM fiduciaries WHERE slug='reliance'"))).scalar_one()
            uc_id = (
                await session.execute(
                    text("SELECT uc.id FROM user_consents uc JOIN consent_purposes cp ON uc.purpose_id=cp.id WHERE uc.user_id=:u AND cp.purpose_code='RELIANCE_RETAIL_LOYALTY'"),
                    {"u": AARAV_ID},
                )
            ).scalar_one()
            ev_id = (await session.execute(text("SELECT id FROM audit_events WHERE user_id=:u LIMIT 1"), {"u": AARAV_ID})).scalar_one()

            created_ids: list[str] = []
            for idx in range(4):
                did = str(uuid.uuid4())
                corr = str(uuid.uuid4())
                created_ids.append(did)
                session.add(
                    WebhookDelivery(
                        id=did,
                        correlation_id=corr,
                        audit_event_id=ev_id,
                        user_id=AARAV_ID,
                        consent_id=uc_id,
                        fiduciary_id=rel_fid,
                        event_type="consent.withdrawal",
                        target_url="http://fiduciary-simulator:8001/mock/reliance/webhook/consent",
                        request_payload={
                            "event_type": "consent.withdrawal",
                            "correlation_id": corr,
                            "fiduciary_slug": "reliance",
                            "pairwise_subject_id": f"pg-skip-subj-{idx}",
                            "purpose_code": "RELIANCE_RETAIL_LOYALTY",
                            "processing_basis": "CONSENT",
                            "notice_version_id": "44444444-4444-4444-8444-444444444402",
                            "notice_snapshot_hash": "hash",
                            "consent_id": uc_id,
                            "consent_status": "WITHDRAWAL_REQUESTED",
                            "key_id": "rel-out-2027-01",
                            "timestamp": now.isoformat(),
                        },
                        key_id="rel-out-2027-01",
                        idempotency_key=f"pg-skip-{idx}-{corr[:8]}",
                        nonce=str(uuid.uuid4()),
                        attempt_count=0,
                        max_attempts=5,
                        status="PENDING",
                        next_retry_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                )
            await session.commit()

        # Run 3 concurrent SKIP LOCKED claimers simultaneously
        res_a, res_b, res_c = await asyncio.gather(
            claim_due_deliveries(mgr.session_factory, settings=settings, batch_size=2),
            claim_due_deliveries(mgr.session_factory, settings=settings, batch_size=2),
            claim_due_deliveries(mgr.session_factory, settings=settings, batch_size=2),
        )
        claimed_ids = [item[0] for item in (*res_a, *res_b, *res_c)]
        assert len(claimed_ids) == 4
        assert len(set(claimed_ids)) == 4
        assert set(claimed_ids) == set(created_ids)
        # 6. Verify PG16 session statement_timeout & stale DISPATCHED lease reclaim under SKIP LOCKED
        async with mgr.session_factory() as session:
            stmt_to = (await session.execute(text("SHOW statement_timeout"))).scalar_one()
            assert stmt_to in ("8s", "8000ms")
            stale_id = created_ids[0]
            await session.execute(
                text(
                    "UPDATE webhook_deliveries SET updated_at = :old_ts WHERE id = :id"
                ),
                {
                    "old_ts": now.replace(year=now.year - 1) if now.month != 2 or now.day != 29 else now,
                    "id": stale_id,
                },
            )
            await session.commit()

        from app.modules.webhooks.service import reclaim_stale_dispatched_deliveries

        async with mgr.session_factory() as session:
            reclaimed_cnt = await reclaim_stale_dispatched_deliveries(session, settings=settings)
            await session.commit()
            assert reclaimed_cnt >= 1
            reclaimed_status = (
                await session.execute(
                    text("SELECT status FROM webhook_deliveries WHERE id = :id"),
                    {"id": stale_id},
                )
            ).scalar_one()
            assert reclaimed_status == "RETRYING"
    finally:
        await sim_engine.dispose()
        await mgr.dispose()
        get_settings.cache_clear()
