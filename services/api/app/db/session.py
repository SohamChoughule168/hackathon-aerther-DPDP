"""Async SQLAlchemy engine/session factory supporting PG16 primary and SQLite local parity."""
from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings


class DatabaseManager:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.engine = self._build_engine(self.settings)
        self.session_factory = async_sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

    @staticmethod
    def _build_engine(settings: Settings) -> AsyncEngine:
        connect_args: dict[str, Any] = {}
        exec_opts: dict[str, Any] = {}
        pool_kwargs: dict[str, Any] = {"pool_pre_ping": True}
        if settings.is_sqlite:
            connect_args = {"check_same_thread": False, "timeout": 30}
            exec_opts = {"schema_translate_map": {"simulator": None}}
        else:
            stmt_ms = max(1000, int(settings.db_statement_timeout_ms))
            connect_args = {
                "timeout": 5.0,
                "command_timeout": max(2.0, stmt_ms / 1000.0 + 1.0),
                "server_settings": {"statement_timeout": str(stmt_ms)},
            }
            pool_kwargs.update(
                {
                    "pool_size": max(2, int(settings.db_pool_size)),
                    "max_overflow": max(0, int(settings.db_max_overflow)),
                    "pool_timeout": max(1.0, float(settings.db_pool_timeout_seconds)),
                    "pool_recycle": max(60, int(settings.db_pool_recycle_seconds)),
                }
            )
        engine = create_async_engine(
            settings.database_url,
            echo=False,
            connect_args=connect_args,
            execution_options=exec_opts if exec_opts else None,
            **pool_kwargs,
        )
        if settings.is_sqlite:
            @event.listens_for(engine.sync_engine, "connect")
            def _enable_sqlite_fks(dbapi_conn, _conn_record):
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.close()
        return engine

    async def dispose(self) -> None:
        await self.engine.dispose()


_default_db_manager: DatabaseManager | None = None


def get_db_manager() -> DatabaseManager:
    global _default_db_manager
    if _default_db_manager is None:
        _default_db_manager = DatabaseManager(get_settings())
    return _default_db_manager


def reset_db_manager(new_manager: DatabaseManager | None) -> None:
    global _default_db_manager
    _default_db_manager = new_manager


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    mgr = get_db_manager()
    async with mgr.session_factory() as session:
        yield session


def sync_sqlite_append_only_triggers(conn) -> None:
    """Ensure SQLite fallback databases still enforce Rule 4 append-only immutability."""
    from sqlalchemy import text

    statements = (
        """
        CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_update
        BEFORE UPDATE ON audit_events
        BEGIN
            SELECT RAISE(ABORT, 'audit_events is append-only under DPDP Rule 4 immutability controls');
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_audit_events_no_delete
        BEFORE DELETE ON audit_events
        BEGIN
            SELECT RAISE(ABORT, 'audit_events is append-only under DPDP Rule 4 immutability controls');
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_consent_notices_no_update
        BEFORE UPDATE ON consent_notices
        BEGIN
            SELECT RAISE(ABORT, 'consent_notices is append-only under DPDP Rule 4 immutability controls');
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_consent_notices_no_delete
        BEFORE DELETE ON consent_notices
        BEGIN
            SELECT RAISE(ABORT, 'consent_notices is append-only under DPDP Rule 4 immutability controls');
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_audit_checkpoint_leaves_no_update
        BEFORE UPDATE ON audit_checkpoint_leaves
        BEGIN
            SELECT RAISE(ABORT, 'audit_checkpoint_leaves is append-only under DPDP Rule 4 immutability controls');
        END;
        """,
        """
        CREATE TRIGGER IF NOT EXISTS trg_audit_checkpoint_leaves_no_delete
        BEFORE DELETE ON audit_checkpoint_leaves
        BEGIN
            SELECT RAISE(ABORT, 'audit_checkpoint_leaves is append-only under DPDP Rule 4 immutability controls');
        END;
        """,
    )
    for stmt in statements:
        conn.execute(text(stmt))
