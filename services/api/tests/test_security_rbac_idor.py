"""Security regression tests: JWT audience separation, IDOR, CSRF, logout JTI, RBAC, and zero PII."""
from __future__ import annotations

import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_idor_jwt_isolation_logout_csrf_and_admin_rbac(aarav_client):
    client = aarav_client["client"]
    settings = aarav_client["settings"]
    aarav_hdr = aarav_client["headers"]
    priya_id = "11111111-1111-4111-8111-111111111112"

    # 1. IDOR: Aarav cannot access Priya's dashboard, preferences, audit history, roots, or exports
    for path in (
        f"/api/dashboard/{priya_id}",
        f"/api/audit/history/{priya_id}",
        f"/api/audit/roots/{priya_id}",
        f"/api/audit/verify-chain/{priya_id}",
        f"/api/audit/export/{priya_id}",
        f"/api/notice/analyses/{priya_id}",
    ):
        r = await client.get(path, headers=aarav_hdr)
        assert r.status_code == 403, f"IDOR check failed on {path}"

    r_pref = await client.patch(
        f"/api/users/{priya_id}/preferences",
        json={"preferred_lang": "mr"},
        headers=aarav_hdr,
    )
    assert r_pref.status_code == 403

    # 2. Citizen JWT rejected on Admin routes
    r_adm = await client.get("/api/admin/fiduciaries/health", headers=aarav_hdr)
    assert r_adm.status_code == 401

    # 3. Admin JWT rejected on Citizen routes & RBAC checks
    viewer_login = await client.post(
        "/api/admin/auth/login",
        json={"username": settings.admin_viewer_username, "password": settings.admin_viewer_password},
    )
    assert viewer_login.status_code == 200
    viewer_hdr = {"Authorization": f"Bearer {viewer_login.headers['x-aether-admin-token']}"}

    r_cit = await client.get(f"/api/dashboard/{aarav_client['user_id']}", headers=viewer_hdr)
    assert r_cit.status_code == 401

    # DPO_VIEWER can read telemetry/audit but cannot rotate keys or inject faults
    assert (await client.get("/api/admin/fiduciaries/health", headers=viewer_hdr)).status_code == 200
    assert (await client.get("/api/admin/audit/events", headers=viewer_hdr)).status_code == 200
    assert (
        await client.patch("/api/admin/simulator/reliance/faults", json={"force_503": True}, headers=viewer_hdr)
    ).status_code == 403
    assert (
        await client.post(
            "/api/admin/webhooks/keys/rotate",
            json={"fiduciary_slug": "reliance", "direction": "OUTBOUND", "new_kid": "rel-out-2027-99"},
            headers=viewer_hdr,
        )
    ).status_code == 403

    # 4. Cookie auth CSRF check + untrusted Origin check
    r_login_cookie = await client.post("/api/auth/demo-login", json={"demo_profile": "aarav_demo"})
    cookie_jar = r_login_cookie.cookies
    r_bad_csrf = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": "33333333-3333-4333-8333-333333333302", "action": "WITHDRAW"},
        cookies=cookie_jar,
        headers={"Idempotency-Key": "idem-csrf-bad", "X-Aether-CSRF": "wrong-token"},
    )
    assert r_bad_csrf.status_code == 403

    r_bad_origin = await client.post(
        "/api/consents/toggle",
        json={"purpose_id": "33333333-3333-4333-8333-333333333302", "action": "WITHDRAW"},
        headers={**aarav_hdr, "Idempotency-Key": "idem-origin-bad", "Origin": "https://evil.example.com"},
    )
    assert r_bad_origin.status_code == 403

    # 5. Logout revokes JTI immediately
    r_out = await client.post("/api/auth/logout", headers=aarav_hdr)
    assert r_out.status_code == 204
    r_after_logout = await client.get("/api/auth/me", headers=aarav_hdr)
    assert r_after_logout.status_code == 401
    assert r_after_logout.json()["error"]["code"] == "TOKEN_REVOKED"


@pytest.mark.asyncio
async def test_database_stores_zero_raw_pii(aarav_client):
    mgr = aarav_client["db_manager"]
    async with mgr.session_factory() as session:
        user_cols = (await session.execute(text("PRAGMA table_info(users)"))).all()
        col_names = {c[1].lower() for c in user_cols}
        assert not (col_names & {"phone", "raw_phone", "aadhaar", "pan", "account_number"})

        users = (await session.execute(text("SELECT id, phone_hash FROM users"))).all()
        for _uid, ph in users:
            assert len(ph) == 64
            assert "9000000001" not in ph
            assert "9000000002" not in ph
