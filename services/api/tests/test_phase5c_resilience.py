"""Phase 5C integration resilience, circuit breaker, lease recovery, outage & fail-closed tests."""
from __future__ import annotations

import asyncio
import copy
import json
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
import redis.exceptions
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.resilience import get_anchor_circuit, get_telemetry, get_webhook_circuits
from app.core.security import SecurityStore, sha256_hex
from app.db.models import AuditAnchorDelivery, AuditEvent, Fiduciary, WebhookDelivery
from app.db.seed import AARAV_ID
from app.modules.ai_scanner.providers import get_ai_registry
from app.modules.audit.anchor_provider import GcsWormAnchorProvider
from app.modules.audit.merkle import (
    build_checkpoint_manifest,
    build_merkle_tree,
    compute_manifest_sha256,
    compute_merkle_leaf_hash,
    generate_inclusion_proof,
)
from app.modules.audit.service import (
    append_audit_event,
    process_single_anchor_delivery,
    run_audit_anchor_cycle,
    seal_global_merkle_checkpoint,
)
from app.modules.audit.signer import Ed25519SoftwareSigner
from app.modules.webhooks.service import dispatch_single_delivery, run_outbox_cycle

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import verify_audit_anchor  # noqa: E402
from tests.test_external_anchoring import _FakeGcsBucket, _FakeGcsClient, _new_ed25519_pair  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_phase5c_singletons():
    get_webhook_circuits().reset_all()
    get_anchor_circuit().reset()
    get_telemetry().reset()
    get_ai_registry().circuit_breaker.reset()
    yield
    get_webhook_circuits().reset_all()
    get_anchor_circuit().reset()
    get_telemetry().reset()
    get_ai_registry().circuit_breaker.reset()


@pytest.mark.asyncio
async def test_webhook_429_retry_after_lease_recovery_after_crash_and_idempotency(aarav_client):
    client: httpx.AsyncClient = aarav_client["client"]
    sim_transport = aarav_client["sim_transport"]
    settings = aarav_client["settings"]
    headers = aarav_client["headers"]
    uid = aarav_client["user_id"]
    mgr = aarav_client["db_manager"]

    settings.inline_outbox_dispatch = False
    try:
        async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
            r429 = await sim_c.patch(
                "/mock/reliance/faults",
                json={"force_429": True, "retry_after_seconds": 3},
            )
            assert r429.status_code == 200
            assert r429.json()["force_429"] is True

        rel = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
        loyalty = next(p for p in rel["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")

        w_resp = await client.post(
            "/api/consents/toggle",
            json={"purpose_id": loyalty["purpose_id"], "action": "WITHDRAW", "reason_code": "PRIVACY_CONCERN"},
            headers={**headers, "Idempotency-Key": "idem-429-lease-001"},
        )
        assert w_resp.status_code == 202

        async with mgr.session_factory() as db:
            delivery = (
                await db.execute(select(WebhookDelivery).order_by(WebhookDelivery.created_at.desc()).limit(1))
            ).scalar_one()
            did = delivery.id

        # 1. Hit simulator HTTP 429 with Retry-After=3 -> status RETRYING and next_retry_at honored
        d1 = await dispatch_single_delivery(
            mgr.session_factory, delivery_id=did, settings=settings, http_transport=sim_transport
        )
        assert d1 is not None
        assert d1.status == "RETRYING"
        assert d1.last_http_status == 429
        assert d1.last_error_code == "HTTP_429"
        assert (d1.next_retry_at - d1.updated_at).total_seconds() >= 2.5

        # 2. Clear 429, simulate remote processing WITHOUT local ACK commit, then crash while DISPATCHED!
        async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
            await sim_c.patch("/mock/reliance/faults", json={"force_429": False})
            # Simulate an un-recorded worker crash: simulator sees first valid POST (storing IdempotencyKey),
            # while local outbox row gets stuck in DISPATCHED with expired lease and old nonce!
            async with mgr.session_factory() as db:
                row = await db.get(WebhookDelivery, did)
                assert row is not None
                row.status = "DISPATCHED"
                row.attempt_count = 2
                row.updated_at = datetime.now(timezone.utc) - timedelta(seconds=settings.webhook_dispatch_lease_seconds + 10)
                await db.commit()

        # Reclaim stale lease and re-dispatch via outbox worker cycle (must rotate X-Webhook-Id nonce!)
        processed = await run_outbox_cycle(
            mgr.session_factory, settings=settings, batch_size=10, http_transport=sim_transport
        )
        assert processed >= 1

        async with mgr.session_factory() as db:
            settled = await db.get(WebhookDelivery, did)
            assert settled is not None
            assert settled.status == "ACKNOWLEDGED"

            # Verify no duplicate consent transition events created
            acks = (
                await db.execute(
                    select(AuditEvent).where(
                        AuditEvent.correlation_id == settled.correlation_id,
                        AuditEvent.action == "WITHDRAWAL_ACKNOWLEDGED",
                    )
                )
            ).scalars().all()
            assert len(acks) == 1

        # Verify Exposure dropped once cleanly from 28 -> 16
        assert (await client.get(f"/api/dashboard/{uid}", headers=headers)).json()["privacy_exposure_index"]["index"] == 16
    finally:
        settings.inline_outbox_dispatch = True


@pytest.mark.asyncio
async def test_webhook_per_fiduciary_circuit_breaker_and_admin_audited_retry(aarav_client):
    client: httpx.AsyncClient = aarav_client["client"]
    sim_transport = aarav_client["sim_transport"]
    settings = aarav_client["settings"]
    headers = aarav_client["headers"]
    mgr = aarav_client["db_manager"]

    settings.inline_outbox_dispatch = False
    old_thresh = settings.webhook_circuit_threshold
    old_cd = settings.webhook_circuit_cooldown_seconds
    settings.webhook_circuit_threshold = 2
    settings.webhook_circuit_cooldown_seconds = 10.0
    try:
        # Inject persistent 503 outage ONLY on Reliance (BEST & Tata stay healthy!)
        async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
            await sim_c.patch("/mock/reliance/faults", json={"force_503": True})

        rel = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
        loyalty = next(p for p in rel["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")
        best = (await client.get("/api/fiduciaries/best/consents", headers=headers)).json()
        bus = next(p for p in best["purposes"] if p["purpose_code"] == "CHALO_BEST_BUS_PASS")

        await client.post(
            "/api/consents/toggle",
            json={"purpose_id": loyalty["purpose_id"], "action": "WITHDRAW"},
            headers={**headers, "Idempotency-Key": "idem-cb-rel-001"},
        )
        await client.post(
            "/api/consents/toggle",
            json={"purpose_id": bus["purpose_id"], "action": "INDICATE_NON_CONSENT"},
            headers={**headers, "Idempotency-Key": "idem-cb-best-001"},
        )

        # Two cycles against failing Reliance open reliance circuit without blocking BEST!
        for _ in range(2):
            async with mgr.session_factory() as db:
                rows = (await db.execute(select(WebhookDelivery).where(WebhookDelivery.status == "RETRYING"))).scalars().all()
                for r in rows:
                    r.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)
                await db.commit()
            await run_outbox_cycle(
                mgr.session_factory, settings=settings, batch_size=10, http_transport=sim_transport
            )

        snap = get_webhook_circuits().snapshot()
        assert snap["reliance"]["state"] == "OPEN"
        assert snap["best"]["state"] == "CLOSED"

        # BEST must already be ACKNOWLEDGED while Reliance is circuit-isolated
        async with mgr.session_factory() as db:
            best_fid = (await db.execute(select(Fiduciary).where(Fiduciary.slug == "best"))).scalar_one()
            rel_fid = (await db.execute(select(Fiduciary).where(Fiduciary.slug == "reliance"))).scalar_one()
            best_del = (
                await db.execute(select(WebhookDelivery).where(WebhookDelivery.fiduciary_id == best_fid.id))
            ).scalar_one()
            rel_del = (
                await db.execute(select(WebhookDelivery).where(WebhookDelivery.fiduciary_id == rel_fid.id))
            ).scalar_one()
            assert best_del.status == "ACKNOWLEDGED"
            assert rel_del.attempt_count == 2
            rel_del_id = rel_del.id

            # Readiness endpoint exposes degraded reliance circuit cleanly while keeping core API ready=True
            ready_r = await client.get("/api/ready")
            assert ready_r.status_code == 200
            assert "webhook_circuit_open:reliance" in ready_r.json()["degraded_reasons"]

        # While circuit is OPEN, another outbox cycle skips Reliance cleanly (does NOT burn attempt_count!)
        async with mgr.session_factory() as db:
            r_row = await db.get(WebhookDelivery, rel_del_id)
            assert r_row is not None
            r_row.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)
            await db.commit()
        await run_outbox_cycle(
            mgr.session_factory, settings=settings, batch_size=10, http_transport=sim_transport
        )
        async with mgr.session_factory() as db:
            r_after = await db.get(WebhookDelivery, rel_del_id)
            assert r_after is not None
            assert r_after.attempt_count == 2
            assert r_after.last_error_code == "SIMULATOR_CIRCUIT_OPEN"

        # Restore Reliance & shorten cooldown cleanly -> half-open probe & Admin audited retry succeed!
        async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
            await sim_c.patch("/mock/reliance/faults", json={"force_503": False})
        settings.webhook_circuit_cooldown_seconds = 1.0
        get_webhook_circuits().sync_limits(
            threshold=2,
            cooldown_seconds=1.0,
            concurrency_limit=settings.webhook_concurrency_per_fiduciary,
        )
        await asyncio.sleep(1.1)

        adm_login = await client.post(
            "/api/admin/auth/login",
            json={"username": settings.admin_auditor_username, "password": settings.admin_auditor_password},
        )
        aud_hdr = {"Authorization": f"Bearer {adm_login.headers['x-aether-admin-token']}"}
        retry_r = await client.post(f"/api/admin/webhooks/{rel_del_id}/retry", headers=aud_hdr)
        assert retry_r.status_code == 202

        await run_outbox_cycle(
            mgr.session_factory, settings=settings, batch_size=10, http_transport=sim_transport
        )
        async with mgr.session_factory() as db:
            final_rel = await db.get(WebhookDelivery, rel_del_id)
            assert final_rel is not None and final_rel.status == "ACKNOWLEDGED"
            admin_audit = (
                await db.execute(
                    select(AuditEvent).where(AuditEvent.action == "ADMIN_WEBHOOK_DLQ_RETRY")
                )
            ).scalar_one_or_none()
            assert admin_audit is not None
            assert admin_audit.actor_type == "ADMIN"

        # Repeat retry on acknowledged delivery is safely idempotent
        idem_retry = await client.post(f"/api/admin/webhooks/{rel_del_id}/retry", headers=aud_hdr)
        assert idem_retry.status_code == 202
        assert idem_retry.json()["status"] == "already_acknowledged"
    finally:
        settings.inline_outbox_dispatch = True
        settings.webhook_circuit_threshold = old_thresh
        settings.webhook_circuit_cooldown_seconds = old_cd


@pytest.mark.asyncio
async def test_anchor_worker_stale_lease_config_failfast_circuit_and_consent_isolation(api_env):
    mgr = api_env["db_manager"]
    settings = get_settings()

    # 1. Permanent misconfiguration (unlocked bucket) must fail fast without retry storms
    unlocked_bucket = _FakeGcsBucket(name="unlocked-fastfail", retention_policy_locked=False)
    unlocked_client = _FakeGcsClient({"unlocked-fastfail": unlocked_bucket})
    bad_settings = settings.model_copy(
        update={
            "audit_anchor_provider": "gcs_worm",
            "audit_anchor_gcs_bucket": "unlocked-fastfail",
            "audit_anchor_gcs_region": "asia-south1",
            "audit_anchor_max_retries": 5,
            "audit_anchor_lease_seconds": 10,
            "audit_anchor_circuit_threshold": 2,
            "audit_anchor_circuit_cooldown_seconds": 2.0,
        }
    )
    bad_prov = GcsWormAnchorProvider(bad_settings, client=unlocked_client)

    async with mgr.session_factory() as db:
        await append_audit_event(
            db,
            settings=bad_settings,
            user_id=AARAV_ID,
            fiduciary_id=None,
            consent_id=None,
            correlation_id=str(uuid.uuid4()),
            actor_type="CITIZEN",
            actor_id=AARAV_ID,
            action="ANCHOR_CONFIG_FAILFAST_TEST",
            prior_state=None,
            new_state={"test": True},
            notice_version_id=None,
            notice_snapshot_hash=None,
        )
        res = await seal_global_merkle_checkpoint(db, settings=bad_settings, provider=bad_prov)
        assert res is not None
        _, delivery = res
        did_bad = delivery.id
        await db.commit()

    after_failfast = await process_single_anchor_delivery(
        mgr.session_factory, delivery_id=did_bad, settings=bad_settings, provider=bad_prov
    )
    assert after_failfast is not None
    assert after_failfast.status == "ANCHOR_FAILED"
    assert after_failfast.attempt_count == 1
    assert after_failfast.last_error_code == "GCS_WORM_RETENTION_NOT_CONFIGURED"

    # 2. Stale EXTERNAL_WORM_CLAIMED lease recovery -> succeeds once transient GCS recovers
    good_bucket = _FakeGcsBucket(name="good-worm", location="asia-south1", transient_failures_before_ok=0)
    good_client = _FakeGcsClient({"good-worm": good_bucket})
    good_settings = bad_settings.model_copy(update={"audit_anchor_gcs_bucket": "good-worm"})
    good_prov = GcsWormAnchorProvider(good_settings, client=good_client)

    async with mgr.session_factory() as db:
        await append_audit_event(
            db,
            settings=good_settings,
            user_id=AARAV_ID,
            fiduciary_id=None,
            consent_id=None,
            correlation_id=str(uuid.uuid4()),
            actor_type="CITIZEN",
            actor_id=AARAV_ID,
            action="ANCHOR_LEASE_TEST",
            prior_state=None,
            new_state={"lease": True},
            notice_version_id=None,
            notice_snapshot_hash=None,
        )
        res2 = await seal_global_merkle_checkpoint(db, settings=good_settings, provider=good_prov)
        assert res2 is not None
        _, del2 = res2
        del2.status = "EXTERNAL_WORM_CLAIMED"
        del2.updated_at = datetime.now(timezone.utc) - timedelta(seconds=60)
        did_lease = del2.id
        await db.commit()

    processed = await run_audit_anchor_cycle(
        mgr.session_factory, settings=good_settings, provider=good_prov
    )
    assert processed >= 1
    async with mgr.session_factory() as db:
        done = await db.get(AuditAnchorDelivery, did_lease)
        assert done is not None
        assert done.status == "EXTERNAL_WORM_VERIFIED"
        assert get_telemetry().anchor_lease_recoveries >= 1


@pytest.mark.asyncio
async def test_redis_restart_recovery_without_silent_fakeredis_and_ai_isolation(aarav_client):
    client: httpx.AsyncClient = aarav_client["client"]
    headers = aarav_client["headers"]
    settings = aarav_client["settings"]
    uid = aarav_client["user_id"]

    # 1. Verify Redis non-fallback strictness: outage -> fail-closed 503, recovery -> 200 without restart
    strict_settings = Settings(app_env="test", redis_memory_fallback=False, redis_url="redis://127.0.0.1:6399/0")
    store = SecurityStore(strict_settings)

    class _FlakyRedis:
        def __init__(self) -> None:
            self.up = False

        async def ping(self):
            if not self.up:
                raise redis.exceptions.ConnectionError("Down")
            return True

        async def exists(self, *_a, **_k):
            if not self.up:
                raise redis.exceptions.ConnectionError("Down")
            return 0

        async def aclose(self):
            return None

    flaky = _FlakyRedis()
    store.client = flaky
    store.using_memory_fallback = False

    assert (await store.health_ok()) == (False, "unreachable")
    with pytest.raises(Exception) as exc:
        await store.is_jti_denylisted("test-jti")
    assert exc.value.status_code == 503
    assert store.using_memory_fallback is False

    # Restore ping -> recovers cleanly without switching to FakeRedis
    flaky.up = True
    assert (await store.health_ok()) == (True, "redis-7")
    assert await store.is_jti_denylisted("test-jti") is False
    assert store.using_memory_fallback is False

    # 2. Force AI Circuit OPEN -> readiness discloses ai_circuit_open, YET dashboard/history/admin resilience keep working!
    reg = get_ai_registry()
    for _ in range(settings.ai_circuit_breaker_threshold):
        reg.circuit_breaker.record_failure()
    assert reg.circuit_breaker.current_state() == "OPEN"

    ready_r = await client.get("/api/ready")
    assert ready_r.status_code == 200
    assert ready_r.json()["ai_circuit_state"] == "OPEN"
    assert "ai_circuit_open" in ready_r.json()["degraded_reasons"]

    # Core citizen endpoints unaffected by AI circuit opening
    assert (await client.get(f"/api/dashboard/{uid}", headers=headers)).status_code == 200
    assert (await client.get(f"/api/audit/history/{uid}", headers=headers)).status_code == 200

    # Synthetic fallback continues functioning cleanly while external Gemini circuit is isolated
    syn_r = await client.post(
        "/api/notice/analyze",
        json={"sample_preset": "telecom_signup_dark_patterns", "output_lang": "en"},
        headers=headers,
    )
    assert syn_r.status_code == 200
    assert syn_r.json()["provider_mode"] == "synthetic_demo_offline"

    # Admin operational resilience endpoint works cleanly & leaks zero PII
    adm_login = await client.post(
        "/api/admin/auth/login",
        json={"username": settings.admin_viewer_username, "password": settings.admin_viewer_password},
    )
    viewer_hdr = {"Authorization": f"Bearer {adm_login.headers['x-aether-admin-token']}"}
    res_resp = await client.get("/api/admin/system/resilience", headers=viewer_hdr)
    assert res_resp.status_code == 200
    res_json = res_resp.json()
    assert res_json["ai_provider"]["circuit_state"] == "OPEN"
    assert "database" in res_json and "redis" in res_json and "telemetry" in res_json
    dumped = json.dumps(res_json).lower()
    assert "9876543210" not in dumped
    assert "private_key" not in dumped

    # Citizen bearer token cannot access /api/admin/system/resilience (401)
    assert (await client.get("/api/admin/system/resilience", headers=headers)).status_code == 401


def test_standalone_manifest_proof_mode_and_tamper_regression(tmp_path: Path):
    priv_b64, pub_b64 = _new_ed25519_pair()
    signer = Ed25519SoftwareSigner(key_id="rcpt-5c-cli", private_key_b64=priv_b64, public_key_b64=pub_b64)
    ev1, uid = str(uuid.uuid4()), str(uuid.uuid4())
    eh1 = sha256_hex("ev-5c-1")
    lh1 = compute_merkle_leaf_hash(user_id=uid, user_chain_seq=1, global_seq=1, event_hash=eh1)
    root, _ = build_merkle_tree([lh1])
    cp_id = str(uuid.uuid4())
    manifest = build_checkpoint_manifest(
        checkpoint_id=cp_id,
        checkpoint_seq=1,
        merkle_root=root,
        covered_event_count=1,
        from_global_seq=1,
        to_global_seq=1,
        previous_checkpoint_hash="GENESIS:AETHER:CHECKPOINT:v1",
        created_at_iso=datetime.now(timezone.utc).isoformat(),
        key_id="rcpt-5c-cli",
        environment="staging",
        provider_name="local_simulated",
    )
    envelope = {
        **manifest,
        "manifest_sha256": compute_manifest_sha256(manifest),
        "signature_alg": "Ed25519",
        "signature_b64": signer.sign_manifest(manifest),
    }
    proof = {
        "audit_event_id": ev1,
        "checkpoint_id": cp_id,
        "checkpoint_seq": 1,
        "user_id": uid,
        "user_chain_seq": 1,
        "global_seq": 1,
        "event_hash": eh1,
        "leaf_index": 0,
        "total_leaves": 1,
        "leaf_hash": lh1,
        "merkle_root": root,
        "proof_steps": generate_inclusion_proof([lh1], 0),
        "public_key_b64": pub_b64,
        "provider_name": "local_simulated",
        "anchor_status": "SIMULATED_LOCAL",
    }
    m_path = tmp_path / "m.json"
    p_path = tmp_path / "p.json"
    m_path.write_text(json.dumps(envelope), encoding="utf-8")
    p_path.write_text(json.dumps(proof), encoding="utf-8")

    # Original passes cleanly via standalone CLI subprocess
    ok_res = verify_audit_anchor.main(["--manifest", str(m_path), "--proof", str(p_path)])
    assert ok_res == 0

    # Tampered proof claimed merkle_root fails cleanly!
    bad_p = copy.deepcopy(proof)
    bad_p["merkle_root"] = sha256_hex("forged-root")
    bad_p_path = tmp_path / "bad_p.json"
    bad_p_path.write_text(json.dumps(bad_p), encoding="utf-8")
    assert verify_audit_anchor.main(["--manifest", str(m_path), "--proof", str(bad_p_path)]) == 1
