"""Dedicated outbox worker using SELECT ... FOR UPDATE SKIP LOCKED and Redis heartbeats."""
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
from app.modules.webhooks.service import run_outbox_cycle


logger = configure_logging()


async def run_worker() -> None:
    settings = get_settings()
    mgr = DatabaseManager(settings)
    sec_store = SecurityStore(settings)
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

    logger.info("Outbox worker starting id=%s", worker_id)
    try:
        while not stop_event.is_set():
            try:
                processed = await run_outbox_cycle(
                    mgr.session_factory, settings=settings, batch_size=10
                )
                if processed:
                    logger.info("Outbox worker processed count=%d", processed)
                await sec_store.set_worker_heartbeat(worker_id, ttl_seconds=30)
            except Exception as exc:
                logger.error("Outbox worker cycle error: %s", type(exc).__name__)
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=1.0)
            except asyncio.TimeoutError:
                pass
    finally:
        logger.info("Outbox worker shutting down id=%s", worker_id)
        await sec_store.shutdown()
        await mgr.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(run_worker())
    except KeyboardInterrupt:
        sys.exit(0)
