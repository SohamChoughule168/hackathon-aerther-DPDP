"""Shared fixtures: isolated SQLite DBs, FakeRedis, in-process Simulator ASGI transport, and auth helpers."""
from __future__ import annotations

import importlib
import sys
from pathlib import Path
from typing import AsyncGenerator

import httpx
import pytest_asyncio

REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "services" / "api"
SIM_DIR = REPO_ROOT / "services" / "fiduciary-simulator"

if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))


def _load_simulator_app(sim_db_path: Path):
    """Import simulator app cleanly under its own package namespace without colliding with api `app`."""
    saved_app_modules = {k: v for k, v in sys.modules.items() if k == "app" or k.startswith("app.")}
    for k in list(saved_app_modules):
        sys.modules.pop(k, None)
    sys.path.insert(0, str(SIM_DIR))
    try:
        import os

        os.environ["SIMULATOR_DATABASE_URL"] = f"sqlite+aiosqlite:///{sim_db_path.as_posix()}"
        sim_cfg = importlib.import_module("app.config")
        sim_cfg.get_settings.cache_clear()
        sim_main = importlib.import_module("app.main")
        sim_sec = importlib.import_module("app.security")
        sim_sec.REVOKED_KIDS.clear()
        return sim_main.app, sim_main.engine, sim_main.ensure_sim_tables
    finally:
        # Remove simulator app modules from sys.modules after saving reference to loaded FastAPI instance
        for k in list(sys.modules):
            if k == "app" or k.startswith("app."):
                sys.modules.pop(k, None)
        sys.modules.update(saved_app_modules)
        if str(SIM_DIR) in sys.path:
            sys.path.remove(str(SIM_DIR))


@pytest_asyncio.fixture()
async def api_env(tmp_path: Path, monkeypatch):
    """Spin up an isolated API app + isolated Simulator ASGI transport backed by fresh temp DBs."""
    api_db = tmp_path / "test_api.db"
    sim_db = tmp_path / "test_sim.db"

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEMO_MODE_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{api_db.as_posix()}")
    monkeypatch.setenv("REDIS_MEMORY_FALLBACK", "true")
    monkeypatch.setenv("INLINE_OUTBOX_DISPATCH", "true")
    monkeypatch.setenv("GEMINI_TIER_MODE", "hackathon_synthetic_demo")
    monkeypatch.setenv("AI_DPA_VERIFIED", "false")
    monkeypatch.setenv("OCR_PII_MASKING_ENABLED", "false")
    monkeypatch.setenv(
        "WEBHOOK_OUTBOUND_KEYS_RELIANCE",
        '{"rel-out-2027-01":"dev-rel-outbound-secret-key-01","rel-out-2027-02":"dev-rel-outbound-secret-key-02"}',
    )

    from app.core.config import get_settings
    from app.core.deps import set_security_store
    from app.core.security import SecurityStore
    from app.db.models import Base
    from app.db.seed import seed_demo_data
    from app.db.session import DatabaseManager, reset_db_manager, sync_sqlite_append_only_triggers
    from app.modules.ai_scanner.providers import get_ai_registry
    from app.modules.webhooks.service import set_default_http_transport

    get_settings.cache_clear()
    get_ai_registry().circuit_breaker.reset()
    settings = get_settings()

    sim_app, sim_engine, ensure_sim_tables = _load_simulator_app(sim_db)
    await ensure_sim_tables(sim_engine)
    sim_transport = httpx.ASGITransport(app=sim_app)
    set_default_http_transport(sim_transport)

    mgr = DatabaseManager(settings)
    reset_db_manager(mgr)
    async with mgr.engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(sync_sqlite_append_only_triggers)

    store = SecurityStore(settings)
    await store.startup()
    set_security_store(store)

    async with mgr.session_factory() as session:
        await seed_demo_data(session, settings)

    # Refresh module-level app settings & sec_store reference cleanly
    import app.main as main_mod
    main_mod.settings = settings
    main_mod.sec_store = store

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main_mod.app),
        base_url="http://testserver",
    ) as client:
        yield {
            "app": main_mod.app,
            "client": client,
            "sim_app": sim_app,
            "sim_transport": sim_transport,
            "settings": settings,
            "db_manager": mgr,
            "sec_store": store,
            "api_db": api_db,
        }

    await get_ai_registry().aclose()
    get_ai_registry().circuit_breaker.reset()
    set_default_http_transport(None)
    await store.shutdown()
    await mgr.dispose()
    await sim_engine.dispose()
    reset_db_manager(None)
    get_settings.cache_clear()


@pytest_asyncio.fixture()
async def aarav_client(api_env) -> AsyncGenerator[dict, None]:
    client: httpx.AsyncClient = api_env["client"]
    resp = await client.post("/api/auth/demo-login", json={"demo_profile": "aarav_demo"})
    assert resp.status_code == 200
    token = resp.headers["x-aether-session-token"]
    body = resp.json()
    yield {
        **api_env,
        "token": token,
        "csrf": body["csrf_token"],
        "user_id": body["user_id"],
        "headers": {
            "Authorization": f"Bearer {token}",
            "X-Aether-CSRF": body["csrf_token"],
        },
    }
