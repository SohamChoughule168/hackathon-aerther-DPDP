"""External CLI helper for resetting and reseeding demo state cleanly without weakening DB triggers."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import get_settings
from app.db.models import Base
from app.db.seed import seed_demo_data
from app.db.session import DatabaseManager


async def reset_and_seed() -> None:
    settings = get_settings()
    if settings.app_env.lower() == "production":
        raise RuntimeError("Refusing demo DB reset in production environment.")

    mgr = DatabaseManager(settings)
    try:
        if settings.is_sqlite:
            db_path = settings.database_url.replace("sqlite+aiosqlite:///", "")
            await mgr.dispose()
            p = Path(db_path)
            if p.exists():
                p.unlink()
            mgr = DatabaseManager(settings)
            async with mgr.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
        else:
            async with mgr.engine.begin() as conn:
                await conn.execute(
                    text(
                        "ALTER TABLE audit_events DISABLE TRIGGER ALL; "
                        "ALTER TABLE consent_notices DISABLE TRIGGER ALL; "
                        "TRUNCATE TABLE consent_receipts, webhook_deliveries, audit_hash_roots, audit_events, notice_analyses, user_consents, consent_purposes, consent_notices, fiduciaries, users, admin_operators, webhook_key_states RESTART IDENTITY CASCADE; "
                        "ALTER TABLE audit_events ENABLE TRIGGER ALL; "
                        "ALTER TABLE consent_notices ENABLE TRIGGER ALL;"
                    )
                )
        async with mgr.session_factory() as session:
            counts = await seed_demo_data(session, settings)
            print(f"Demo DB reset and reseeded cleanly: {counts}")
    finally:
        await mgr.dispose()


if __name__ == "__main__":
    asyncio.run(reset_and_seed())
