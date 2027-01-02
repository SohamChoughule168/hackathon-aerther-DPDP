"""Dedicated background worker running transactional webhook outbox + async WORM audit anchoring."""
from __future__ import annotations

import asyncio
import os
import signal
import socket
import sys

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import SecurityStore
from app.db.session import DatabaseManager
from app.modules.audit.anchor_provider import build_anchor_provider
from app.modules.audit.service import run_audit_anchor_cycle
from app.modules.webhooks.service import run_outbox_cycle


logger = configure_logging()


async def run_worker() -> None:
    settings = get_settings()
    mgr = DatabaseManager(settings)
    sec_store = SecurityStore(settings)
    anchor_provider = build_anchor_provider(settings)
    await sec_store.startup()

    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    stop_event = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig_name in ("SIGTERM", "SIGINT"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                loop.add_signal_handler(sig, stop_event.set)
            except NotImplementedError:
                pass

    logger.info(
        "Outbox & audit anchor worker starting id=%s anchor_provider=%s",
        worker_id,
        anchor_provider.provider_name,
    )
    try:
        while not stop_event.is_set():
            try:
                processed = await run_outbox_cycle(
                    mgr.session_factory, settings=settings, batch_size=10
                )
                anchored = await run_audit_anchor_cycle(
                    mgr.session_factory,
                    settings=settings,
                    provider=anchor_provider,
                    batch_size=5,
                )
                if processed or anchored:
                    logger.info(
                        "Worker cycle processed_webhooks=%d anchored_checkpoints=%d",
                        processed,
                        anchored,
                    )
                await sec_store.set_worker_heartbeat(
                    worker_id,
                    ttl_seconds=45,
                    anchor_provider=anchor_provider.provider_name,
                    status_note="healthy",
                )
            except Exception as exc:
                logger.error("Worker cycle error: %s", type(exc).__name__)
                await sec_store.set_worker_heartbeat(
                    worker_id,
                    ttl_seconds=45,
                    anchor_provider=anchor_provider.provider_name,
                    status_note=f"degraded:{type(exc).__name__}",
                )
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=1.0)
            except asyncio.TimeoutError:
                pass
    finally:
        logger.info("Worker shutting down id=%s", worker_id)
        await anchor_provider.aclose()
        await sec_store.shutdown()
        await mgr.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        sys.exit(0)
