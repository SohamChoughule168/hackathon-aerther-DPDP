"""End-to-end tests for the core vertical slice (AC-01..AC-07, AC-10) + deletion separation."""
from __future__ import annotations

import asyncio

import pytest


@pytest.mark.asyncio
async def test_vertical_slice_withdrawal_webhook_ack_exposure_and_export(aarav_client):
    client = aarav_client["client"]
    uid = aarav_client["user_id"]
    headers = aarav_client["headers"]

    # AC-01: Dashboard opens with 28/100 Exposure Index and 3 simulated companies
    dash_resp = await client.get(f"/api/dashboard/{uid}", headers=headers)
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["privacy_exposure_index"]["index"] == 28
    assert dash["privacy_exposure_index"]["is_regulatory_metric"] is False
    assert dash["privacy_exposure_index"]["direction"] == "LOWER_IS_LESS_EXPOSURE"
    assert len(dash["fiduciaries"]) == 3
    assert all(f["is_simulator"] is True for f in dash["fiduciaries"])

    # AC-02 & AC-10: Open Reliance in Hindi & English
    rel_hi = await client.get("/api/fiduciaries/reliance/consents?lang=hi", headers=headers)
    assert rel_hi.status_code == 200
    assert rel_hi.json()["purposes"][0]["localized_summary"]["title"] != ""

    rel = (await client.get("/api/fiduciaries/reliance/consents?lang=en", headers=headers)).json()
    loyalty = next(p for p in rel["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")
    assert loyalty["processing_basis"] == "CONSENT"
    assert loyalty["consent_status"] == "GRANTED"
    assert loyalty["processing_status"] == "ACTIVE"

    # AC-03: Withdraw optional marketing consent -> 202 Accepted in synchronous state
    w_resp = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": loyalty["purpose_id"], "action": "WITHDRAW", "reason_code": "EXCESSIVE_PROFILING"},
        headers={**headers, "Idempotency-Key": "idem-slice-withdraw-001"},
    )
    assert w_resp.status_code == 202
    w_body = w_resp.json()
    assert w_body["consent_status"] == "WITHDRAWAL_REQUESTED"
    assert w_body["processing_status"] == "PAUSED"
    assert w_body["deletion_status"] == "NONE"
    assert w_body["retention_status"] == "STATUTORY_AUDIT_7YR"
    assert w_body["webhook_delivery_status"] == "PENDING"
    assert w_body["updated_privacy_exposure_index"] == 16

    # Wait briefly for BackgroundTasks outbox -> simulator -> verified inbound ACK
    await asyncio.sleep(0.1)

    rel_after = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
    loyalty_after = next(p for p in rel_after["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")
    assert loyalty_after["consent_status"] == "WITHDRAWN"
    assert loyalty_after["processing_status"] == "STOPPED"
    assert loyalty_after["deletion_status"] == "ELIGIBLE"
    assert loyalty_after["retention_status"] == "STATUTORY_AUDIT_7YR"
    assert loyalty_after["last_webhook_status"] == "ACKNOWLEDGED"
    assert loyalty_after["last_simulator_tx_ref"].startswith("SIM-REL-")

    # Verify simulator record also transitioned to PAUSED
    async with __import__("httpx").AsyncClient(
        transport=aarav_client["sim_transport"], base_url="http://sim"
    ) as sim_c:
        rec_resp = await sim_c.get("/mock/reliance/records")
        assert rec_resp.status_code == 200
        recs = rec_resp.json()["records"]
        assert any(r["purpose_code"] == "RELIANCE_RETAIL_LOYALTY" and r["state"] == "PAUSED" for r in recs)

    # Dashboard drops cleanly from 28 -> 16
    dash2 = (await client.get(f"/api/dashboard/{uid}", headers=headers)).json()
    assert dash2["privacy_exposure_index"]["index"] == 16

    # AC-06: Audit timeline includes WITHDRAWAL_REQUESTED, WITHDRAWAL_ACKNOWLEDGED, PROCESSING_STOPPED & DATA_SHARING_RECORDED
    hist = (await client.get(f"/api/audit/history/{uid}?limit=50", headers=headers)).json()
    actions = [ev["action"] for ev in hist["items"]]
    assert "PROCESSING_STOPPED" in actions
    assert "WITHDRAWAL_ACKNOWLEDGED" in actions
    assert "WITHDRAWAL_REQUESTED" in actions
    assert "DATA_SHARING_RECORDED" in actions

    receipt_ev = next(ev for ev in hist["items"] if ev["action"] == "PROCESSING_STOPPED" and ev["receipt_id"])
    ver_resp = await client.get(f"/api/audit/receipts/{receipt_ev['receipt_id']}/verify", headers=headers)
    assert ver_resp.status_code == 200
    assert ver_resp.json()["signature_valid"] is True
    assert ver_resp.json()["hash_chain_valid"] is True
    assert ver_resp.json()["anchor_verified"] is True

    # Verify hash-chain + hash roots + retrievable 7-year notice
    chain_resp = await client.get(f"/api/audit/verify-chain/{uid}", headers=headers)
    assert chain_resp.status_code == 200
    assert chain_resp.json()["chain_valid"] is True
    assert chain_resp.json()["anchor_verified"] is True

    nvid = loyalty_after["notice_version_id"]
    notice_resp = await client.get(f"/api/notices/{nvid}?lang=mr", headers=headers)
    assert notice_resp.status_code == 200
    assert "DPDP Notice v2.1" in notice_resp.json()["full_notice_text"]

    # AC-07: Export JSON & ReportLab PDF
    json_exp = await client.get(f"/api/audit/export/{uid}?format=json", headers=headers)
    assert json_exp.status_code == 200
    exp_data = json_exp.json()
    assert nvid in exp_data["notices"]
    assert exp_data["chain_verification"]["chain_valid"] is True
    assert len(exp_data["what_this_does_not_prove"]) >= 2

    pdf_exp = await client.get(f"/api/audit/export/{uid}?format=pdf", headers=headers)
    assert pdf_exp.status_code == 200
    assert pdf_exp.headers["content-type"].startswith("application/pdf")
    assert pdf_exp.content.startswith(b"%PDF-")

    # Separate deletion request on WITHDRAWN optional purpose -> SIMULATED_DELETED while retaining 7-yr audit
    del_resp = await client.post(
        "/api/consents/delete-request",
        json={"purpose_id": loyalty["purpose_id"]},
        headers={**headers, "Idempotency-Key": "idem-slice-delete-001"},
    )
    assert del_resp.status_code == 202
    await asyncio.sleep(0.1)
    rel_del = (await client.get("/api/fiduciaries/reliance/consents", headers=headers)).json()
    loyalty_del = next(p for p in rel_del["purposes"] if p["purpose_code"] == "RELIANCE_RETAIL_LOYALTY")
    assert loyalty_del["deletion_status"] == "SIMULATED_DELETED"
    assert loyalty_del["retention_status"] == "STATUTORY_AUDIT_7YR"
