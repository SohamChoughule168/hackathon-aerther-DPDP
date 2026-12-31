"""Tier-1 OpenAPI 3.1 validation, Alembic upgrade/downgrade verification, and append-only DB checks."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from openapi_spec_validator import validate
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError, DatabaseError

REPO_ROOT = Path(__file__).resolve().parents[3]
API_DIR = REPO_ROOT / "services" / "api"


def test_openapi_yaml_full_semantic_and_ref_validation():
    spec_path = REPO_ROOT / "docs" / "api" / "openapi.yaml"
    spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    validate(spec)

    refs: list[str] = []

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "$ref" and isinstance(v, str):
                    refs.append(v)
                else:
                    walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(spec)
    assert len(refs) >= 40
    for ptr in refs:
        assert ptr.startswith("#/")
        cur = spec
        for seg in ptr[2:].split("/"):
            cur = cur[seg.replace("~1", "/").replace("~0", "~")]


def test_alembic_upgrade_downgrade_upgrade_cycle(tmp_path: Path):
    mig_db = tmp_path / "mig_cycle.db"
    env = dict(os.environ)
    env["ALEMBIC_DATABASE_URL"] = f"sqlite:///{mig_db.as_posix()}"
    alembic_bin = Path(sys.executable).parent / "alembic.exe"
    if not alembic_bin.exists():
        alembic_bin = Path(sys.executable).parent / "alembic"

    for cmd in (
        [str(alembic_bin), "upgrade", "head"],
        [str(alembic_bin), "downgrade", "-1"],
        [str(alembic_bin), "upgrade", "head"],
    ):
        res = subprocess.run(cmd, cwd=str(API_DIR), env=env, capture_output=True, text=True)
        assert res.returncode == 0, res.stderr


@pytest.mark.asyncio
async def test_audit_events_and_consent_notices_append_only_triggers(api_env):
    mgr = api_env["db_manager"]
    async with mgr.session_factory() as session:
        with pytest.raises((DatabaseError, OperationalError, IntegrityError)):
            await session.execute(text("UPDATE audit_events SET action = 'TAMPERED'"))
            await session.commit()
        await session.rollback()

        with pytest.raises((DatabaseError, OperationalError, IntegrityError)):
            await session.execute(text("DELETE FROM audit_events"))
            await session.commit()
        await session.rollback()

        with pytest.raises((DatabaseError, OperationalError, IntegrityError)):
            await session.execute(text("UPDATE consent_notices SET notice_version = 'tampered'"))
            await session.commit()
        await session.rollback()

        with pytest.raises((DatabaseError, OperationalError, IntegrityError)):
            await session.execute(text("DELETE FROM consent_notices"))
            await session.commit()
        await session.rollback()
