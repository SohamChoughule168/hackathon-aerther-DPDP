"""Webhook cryptography, directional keys, replay/idempotency, fault retry & revocation tests."""
from __future__ import annotations

import asyncio
import json
import time
import uuid

import httpx
import pytest

from app.core.security import canonical_json_bytes, sign_webhook_body
from app.modules.webhooks.service import compute_backoff_seconds, dispatch_single_delivery


@pytest.mark.asyncio
async def test_directional_key_isolation_replay_and_tamper_guards(aarav_client):
    sim_transport = aarav_client["sim_transport"]
    client: httpx.AsyncClient = aarav_client["client"]
    settings = aarav_client["settings"]

    valid_payload = {
        "event_type": "consent.withdrawal",
        "correlation_id": str(uuid.uuid4()),
        "fiduciary_slug": "reliance",
        "pairwise_subject_id": "pairwise-demo-subj-01",
        "purpose_code": "RELIANCE_RETAIL_LOYALTY",
        "processing_basis": "CONSENT",
        "notice_version_id": "44444444-4444-4444-8444-444444444402",
        "notice_snapshot_hash": "abc123",
        "consent_id": "55555555-5555-4555-8555-555555555502",
        "consent_status": "WITHDRAWAL_REQUESTED",
        "key_id": "rel-out-2027-01",
        "timestamp": "2026-12-31T00:00:00+00:00",
    }
    raw_bytes = canonical_json_bytes(valid_payload)
    out_secret = settings.get_keyring("reliance", "OUTBOUND")["rel-out-2027-01"]
    in_secret = settings.get_keyring("reliance", "INBOUND")["rel-in-2027-01"]

    async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
        # 1. Wrong direction (inbound key on outbound endpoint) -> 401
        bad_dir_sig, _ = sign_webhook_body(in_secret, "rel-in-2027-01", raw_bytes)
        r_dir = await sim_c.post(
            "/mock/reliance/webhook/consent",
            content=raw_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Key-Id": "rel-in-2027-01",
                "X-Webhook-Signature": bad_dir_sig,
                "X-Webhook-Id": str(uuid.uuid4()),
                "Idempotency-Key": "idem-wrong-dir",
            },
        )
        assert r_dir.status_code == 401

        # 2. Expired timestamp (-600s) -> 401
        exp_sig, _ = sign_webhook_body(out_secret, "rel-out-2027-01", raw_bytes, ts=int(time.time()) - 600)
        r_exp = await sim_c.post(
            "/mock/reliance/webhook/consent",
            content=raw_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Key-Id": "rel-out-2027-01",
                "X-Webhook-Signature": exp_sig,
                "X-Webhook-Id": str(uuid.uuid4()),
                "Idempotency-Key": "idem-expired",
            },
        )
        assert r_exp.status_code == 401

        # 3. Valid outbound webhook -> 200 signed with INBOUND kid
        good_sig, _ = sign_webhook_body(out_secret, "rel-out-2027-01", raw_bytes)
        nonce_val = str(uuid.uuid4())
        r_ok = await sim_c.post(
            "/mock/reliance/webhook/consent",
            content=raw_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Key-Id": "rel-out-2027-01",
                "X-Webhook-Signature": good_sig,
                "X-Webhook-Id": nonce_val,
                "Idempotency-Key": "idem-replay-check-1",
            },
        )
        assert r_ok.status_code == 200
        assert r_ok.headers["x-webhook-key-id"].startswith("rel-in-")

        # 4. Exact same nonce replayed -> 409 REPLAY_DETECTED
        r_rep = await sim_c.post(
            "/mock/reliance/webhook/consent",
            content=raw_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Key-Id": "rel-out-2027-01",
                "X-Webhook-Signature": good_sig,
                "X-Webhook-Id": nonce_val,
                "Idempotency-Key": "idem-replay-check-1",
            },
        )
        assert r_rep.status_code == 409
        assert r_rep.json()["error"]["code"] == "REPLAY_DETECTED"

        # 5. New nonce + same idempotency-key + DIFFERENT payload -> 409 IDEMPOTENCY_CONFLICT
        diff_bytes = canonical_json_bytes({**valid_payload, "consent_status": "GRANTED"})
        diff_sig, _ = sign_webhook_body(out_secret, "rel-out-2027-01", diff_bytes)
        r_diff = await sim_c.post(
            "/mock/reliance/webhook/consent",
            content=diff_bytes,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Key-Id": "rel-out-2027-01",
                "X-Webhook-Signature": diff_sig,
                "X-Webhook-Id": str(uuid.uuid4()),
                "Idempotency-Key": "idem-replay-check-1",
            },
        )
        assert r_diff.status_code == 409
        assert r_diff.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"

    # 6. Wrong direction on Consent Manager /api/webhooks/fiduciary-ack (outbound key on inbound endpoint) -> 401
    ack_body = canonical_json_bytes(
        {
            "event_type": "withdrawal.acknowledged",
            "correlation_id": str(uuid.uuid4()),
            "fiduciary_slug": "reliance",
            "consent_id": "55555555-5555-4555-8555-555555555502",
            "simulator_state": "PAUSED",
            "simulator_tx_ref": "SIM-REL-1234",
            "key_id": "rel-out-2027-01",
            "is_simulated": True,
            "acknowledged_at": "2026-12-31T00:00:00+00:00",
        }
    )
    bad_ack_sig, _ = sign_webhook_body(out_secret, "rel-out-2027-01", ack_body)
    r_ack = await client.post(
        "/api/webhooks/fiduciary-ack",
        content=ack_body,
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Key-Id": "rel-out-2027-01",
            "X-Webhook-Signature": bad_ack_sig,
            "X-Webhook-Id": str(uuid.uuid4()),
            "Idempotency-Key": "ack-wrong-dir",
        },
    )
    assert r_ack.status_code == 401


@pytest.mark.asyncio
async def test_outbox_retry_backoff_dlq_and_admin_recovery_idempotency(aarav_client):
    assert 0.75 <= compute_backoff_seconds(1) <= 1.25
    assert 6.0 <= compute_backoff_seconds(4) <= 10.0

    client: httpx.AsyncClient = aarav_client["client"]
    sim_transport = aarav_client["sim_transport"]
    settings = aarav_client["settings"]
    headers = aarav_client["headers"]
    uid = aarav_client["user_id"]

    # Turn off automatic inline dispatch so we inspect retry -> DLQ -> recovery deterministically
    settings.inline_outbox_dispatch = False
    try:
        # Force 503 outage in Reliance simulator
        async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
            await sim_c.patch("/mock/reliance/faults", json={"force_503": True})

        rel = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
        loyalty = next(p for p in rel["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")

        w_resp = await client.post(
            "/api/consents/toggle",
            json={"purpose_id": loyalty["purpose_id"], "action": "WITHDRAW"},
            headers={**headers, "Idempotency-Key": "idem-fault-retry-001"},
        )
        assert w_resp.status_code == 202

        # Login as AUDITOR
        aud_login = await client.post(
            "/api/admin/auth/login",
            json={"username": settings.admin_auditor_username, "password": settings.admin_auditor_password},
        )
        assert aud_login.status_code == 200
        aud_hdr = {"Authorization": f"Bearer {aud_login.headers['x-aether-admin-token']}"}

        deliveries = (await client.get("/api/admin/webhooks/deliveries", headers=aud_hdr)).json()["items"]
        target_del = deliveries[0]["delivery_id"]

        # Exhaust 5 attempts -> transitions to FAILED_DLQ
        for _ in range(5):
            await dispatch_single_delivery(
                aarav_client["db_manager"].session_factory,
                delivery_id=target_del,
                settings=settings,
                http_transport=sim_transport,
            )

        dlq_list = (
            await client.get("/api/admin/webhooks/deliveries?status=FAILED_DLQ", headers=aud_hdr)
        ).json()["items"]
        assert any(d["delivery_id"] == target_del and d["attempt_count"] == 5 for d in dlq_list)

        # Heal simulator 503 & retry via Auditor
        async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
            await sim_c.patch("/mock/reliance/faults", json={"force_503": False})

        settings.inline_outbox_dispatch = True
        retry_resp = await client.post(f"/api/admin/webhooks/{target_del}/retry", headers=aud_hdr)
        assert retry_resp.status_code == 202
        await asyncio.sleep(0.1)

        # Verify clean idempotent settlement & single WITHDRAWAL_ACKNOWLEDGED
        hist = (await client.get(f"/api/audit/history/{uid}?limit=50", headers=headers)).json()
        ack_events = [e for e in hist["items"] if e["action"] == "WITHDRAWAL_ACKNOWLEDGED"]
        assert len(ack_events) == 1
        assert (await client.get(f"/api/dashboard/{uid}", headers=headers)).json()["privacy_exposure_index"]["index"] == 16
    finally:
        settings.inline_outbox_dispatch = True


@pytest.mark.asyncio
async def test_emergency_key_revocation_returns_401_key_revoked(aarav_client):
    client: httpx.AsyncClient = aarav_client["client"]
    sim_transport = aarav_client["sim_transport"]
    settings = aarav_client["settings"]

    adm_login = await client.post(
        "/api/admin/auth/login",
        json={"username": settings.admin_demo_username, "password": settings.admin_demo_password},
    )
    adm_hdr = {"Authorization": f"Bearer {adm_login.headers['x-aether-admin-token']}"}

    rev_resp = await client.post(
        "/api/admin/webhooks/keys/rel-out-2027-01/revoke",
        json={"revocation_reason": "Emergency drill test"},
        headers=adm_hdr,
    )
    assert rev_resp.status_code == 200
    assert rev_resp.json()["status"] == "REVOKED"

    # Simulator now rejects any webhook signed by revoked key with 401 KEY_REVOKED (async sync)
    async with httpx.AsyncClient(transport=sim_transport, base_url="http://sim") as sim_c:
        await sim_c.post("/mock/reliance/keys/sync", json={"kid": "rel-out-2027-01", "action": "REVOKE"})
        body = canonical_json_bytes({"ping": True})
        out_sec = settings.get_keyring("reliance", "OUTBOUND")["rel-out-2027-01"]
        sig, _ = sign_webhook_body(out_sec, "rel-out-2027-01", body)
        r = await sim_c.post(
            "/mock/reliance/webhook/consent",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Webhook-Key-Id": "rel-out-2027-01",
                "X-Webhook-Signature": sig,
                "X-Webhook-Id": str(uuid.uuid4()),
                "Idempotency-Key": "idem-revoked-check",
            },
        )
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "KEY_REVOKED"
