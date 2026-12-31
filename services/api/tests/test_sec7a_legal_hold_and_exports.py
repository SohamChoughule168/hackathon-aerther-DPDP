"""Verify Section 7(a) INDICATE_NON_CONSENT, Legal-Hold vs Optional separation, and DENY Rule 4 capture."""
from __future__ import annotations

import asyncio

import pytest


@pytest.mark.asyncio
async def test_sec7a_indicate_non_consent_and_cessation_alias(aarav_client):
    client = aarav_client["client"]
    uid = aarav_client["user_id"]
    headers = aarav_client["headers"]

    best = (await client.get("/api/fiduciaries/best/consents", headers=headers)).json()
    bus_pass = next(p for p in best["purposes"] if p["purpose_code"] == "CHALO_BEST_BUS_PASS")
    assert bus_pass["processing_basis"] == "LEGITIMATE_USE"
    assert bus_pass["legitimate_use_subground"] == "SEC_7A_VOLUNTARY"

    # Sec 6 WITHDRAW must be rejected because basis is LEGITIMATE_USE
    bad_w = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": bus_pass["purpose_id"], "action": "WITHDRAW"},
        headers={**headers, "Idempotency-Key": "idem-sec7a-bad-withdraw"},
    )
    assert bad_w.status_code == 422
    assert bad_w.json()["error"]["code"] == "INVALID_PROCESSING_BASIS_FOR_WITHDRAWAL"

    # Sec 7(a) INDICATE_NON_CONSENT must SUCCEED on SEC_7A_VOLUNTARY
    ok_nc = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": bus_pass["purpose_id"], "action": "INDICATE_NON_CONSENT", "reason_code": "NO_LONGER_NEEDED"},
        headers={**headers, "Idempotency-Key": "idem-sec7a-nonconsent-001"},
    )
    assert ok_nc.status_code == 202
    assert ok_nc.json()["consent_status"] == "NON_CONSENT_REQUESTED"
    assert ok_nc.json()["processing_status"] == "PAUSED"

    await asyncio.sleep(0.1)

    best_after = (await client.get("/api/fiduciaries/best/consents", headers=headers)).json()
    bus_after = next(p for p in best_after["purposes"] if p["purpose_code"] == "CHALO_BEST_BUS_PASS")
    assert bus_after["consent_status"] == "NON_CONSENT_INDICATED"
    assert bus_after["processing_status"] == "STOPPED"
    assert bus_after["last_webhook_status"] == "ACKNOWLEDGED"


@pytest.mark.asyncio
async def test_legal_hold_blocks_withdrawal_and_erasure_cleanly(aarav_client):
    client = aarav_client["client"]
    uid = aarav_client["user_id"]
    headers = aarav_client["headers"]

    rel = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
    kyc = next(p for p in rel["purposes"] if p["purpose_code"] == "JIO_TELECOM_KYC")
    assert kyc["retention_constraint"] == "STATUTORY_RETENTION_HOLD"
    assert kyc["deletion_status"] == "BLOCKED_BY_LEGAL_HOLD"

    # Withdrawal on SEC_7E_LEGAL_DUTY fails 422
    w_resp = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": kyc["purpose_id"], "action": "WITHDRAW"},
        headers={**headers, "Idempotency-Key": "idem-hold-withdraw"},
    )
    assert w_resp.status_code == 422
    assert w_resp.json()["error"]["code"] == "INVALID_PROCESSING_BASIS_FOR_WITHDRAWAL"

    # Sec 7(a) INDICATE_NON_CONSENT fails on SEC_7E_LEGAL_DUTY
    nc_resp = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": kyc["purpose_id"], "action": "REQUEST_CESSATION"},
        headers={**headers, "Idempotency-Key": "idem-hold-sec7a"},
    )
    assert nc_resp.status_code == 422
    assert nc_resp.json()["error"]["code"] == "SEC7A_NON_CONSENT_NOT_APPLICABLE"

    # Erasure request blocked with explicit legal hold details + audit log
    del_resp = await client.post(
        "/api/consents/delete-request",
        json={"purpose_id": kyc["purpose_id"]},
        headers={**headers, "Idempotency-Key": "idem-hold-delete"},
    )
    assert del_resp.status_code == 422
    assert del_resp.json()["error"]["code"] == "DELETION_BLOCKED_BY_LEGAL_HOLD"
    assert del_resp.json()["error"]["details"]["legal_hold_basis"] is not None

    hist = (await client.get(f"/api/audit/history/{uid}", headers=headers)).json()
    assert any(ev["action"] == "DELETION_BLOCKED_BY_LEGAL_HOLD" for ev in hist["items"])


@pytest.mark.asyncio
async def test_consent_deny_and_rule4_record_retention(aarav_client):
    client = aarav_client["client"]
    uid = aarav_client["user_id"]
    headers = aarav_client["headers"]

    rel = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
    partner_sms = next(p for p in rel["purposes"] if p["purpose_code"] == "RELIANCE_PARTNER_SMS")
    assert partner_sms["consent_status"] == "NOT_GRANTED"

    deny_resp = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": partner_sms["purpose_id"], "action": "DENY", "reason_code": "PRIVACY_CONCERN"},
        headers={**headers, "Idempotency-Key": "idem-deny-partner-sms"},
    )
    assert deny_resp.status_code == 200
    assert deny_resp.json()["consent_status"] == "CONSENT_DENIED"
    assert deny_resp.json()["updated_privacy_exposure_index"] == 28

    hist = (await client.get(f"/api/audit/history/{uid}", headers=headers)).json()
    assert any(ev["action"] == "CONSENT_DENIED" for ev in hist["items"])
