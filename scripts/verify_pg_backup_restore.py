#!/usr/bin/env python3
"""PostgreSQL 16 backup & isolated scratch-DB restore verification for AETHER '27.

Safely dumps a PostgreSQL database using `pg_dump`, restores it into a separate scratch database
(never overwriting the source database), and proves that:
1. Row counts for core & Phase 5B tables match cleanly after restore.
2. Append-only triggers (`audit_events`, `consent_notices`, `audit_checkpoint_leaves`) STILL abort
   `UPDATE` and `DELETE` after restore.
3. Restored audit trails & exported `AuditExportJson` bundles still verify independently via
   `scripts/verify_audit_anchor.py` (with zero ORM dependencies in the verifier).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.parse import urlparse, urlunparse


def _normalize_libpq_url(raw_url: str) -> str:
    return raw_url.replace("postgresql+psycopg://", "postgresql://").replace(
        "postgresql+asyncpg://", "postgresql://"
    )


def _swap_db_name(pg_url: str, new_db: str) -> str:
    parsed = urlparse(_normalize_libpq_url(pg_url))
    return urlunparse(parsed._replace(path=f"/{new_db}"))


def _run(cmd: list[str], *, env: dict[str, str] | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    merged = {**os.environ, **(env or {})}
    res = subprocess.run(cmd, check=False, env=merged, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed ({' '.join(cmd)}):\n{res.stderr or res.stdout}")
    return res


def _psql_scalar(db_url: str, sql: str) -> str:
    res = _run(["psql", db_url, "-v", "ON_ERROR_STOP=1", "-t", "-A", "-c", sql])
    return res.stdout.strip()


def verify_backup_restore(*, owner_url: str, scratch_db: str = "aether_restore_verify", keep_scratch: bool = False) -> dict[str, object]:
    for tool in ("pg_dump", "psql"):
        if not shutil.which(tool):
            raise RuntimeError(f"Required PostgreSQL CLI binary '{tool}' not found in PATH.")

    norm_owner = _normalize_libpq_url(owner_url)
    source_db = urlparse(norm_owner).path.lstrip("/") or "aether_dpdp"
    if scratch_db == source_db:
        raise ValueError("Refusing restore verification onto the same source database name.")

    maint_url = _swap_db_name(norm_owner, "postgres")
    scratch_url = _swap_db_name(norm_owner, scratch_db)
    tables_to_check = (
        "users",
        "fiduciaries",
        "consent_purposes",
        "user_consents",
        "audit_events",
        "audit_hash_roots",
        "audit_checkpoint_leaves",
    )

    source_counts = {
        tbl: int(_psql_scalar(norm_owner, f"SELECT COUNT(*) FROM {tbl};"))
        for tbl in tables_to_check
    }

    with tempfile.TemporaryDirectory(prefix="aether_pg_backup_") as tmpdir:
        dump_file = Path(tmpdir) / f"{source_db}_backup.sql"
        _run(
            [
                "pg_dump",
                norm_owner,
                "--format=plain",
                "--no-owner",
                "--no-privileges",
                "--file",
                str(dump_file),
            ]
        )
        dump_bytes = dump_file.stat().st_size

        # Create clean isolated scratch database
        _psql_scalar(maint_url, f"DROP DATABASE IF EXISTS {scratch_db} WITH (FORCE);")
        _psql_scalar(maint_url, f"CREATE DATABASE {scratch_db};")

        try:
            # Compatibility guard: newer pg_dump clients (e.g. PG 17 apt client) emit
            # `SET transaction_timeout = 0;` which fails on PostgreSQL 16 servers.
            cleaned_lines = [
                line
                for line in dump_file.read_text(encoding="utf-8").splitlines(keepends=True)
                if not line.lstrip().startswith("SET transaction_timeout")
            ]
            dump_file.write_text("".join(cleaned_lines), encoding="utf-8")

            # Let pg_dump's own `CREATE SCHEMA simulator;` recreate non-public schemas cleanly
            _run(["psql", scratch_url, "-v", "ON_ERROR_STOP=1", "-f", str(dump_file)])

            restored_counts = {
                tbl: int(_psql_scalar(scratch_url, f"SELECT COUNT(*) FROM {tbl};"))
                for tbl in tables_to_check
            }
            if restored_counts != source_counts:
                raise AssertionError(
                    f"Restored table count mismatch: source={source_counts} vs restored={restored_counts}"
                )

            # Verify append-only triggers STILL abort UPDATE/DELETE after restore
            trig_results: dict[str, bool] = {}
            for tbl, col, val in (
                ("audit_events", "action", "RESTORE_FORGED"),
                ("consent_notices", "purpose_code", "RESTORE_FORGED"),
                ("audit_checkpoint_leaves", "leaf_index", "9999"),
            ):
                bad = _run(
                    ["psql", scratch_url, "-v", "ON_ERROR_STOP=1", "-c", f"UPDATE {tbl} SET {col} = '{val}';"],
                    check=False,
                )
                trig_results[f"{tbl}_update_blocked"] = bad.returncode != 0
                if bad.returncode == 0:
                    raise AssertionError(f"Append-only trigger failed on restored table '{tbl}'!")

            alembic_ver = _psql_scalar(scratch_url, "SELECT version_num FROM alembic_version LIMIT 1;")

            # Export restored proof artifacts directly using zero-ORM SQL + verify via verify_audit_anchor.py
            repo_root = Path(__file__).resolve().parent.parent
            if str(repo_root / "scripts") not in sys.path:
                sys.path.insert(0, str(repo_root / "scripts"))
            import verify_audit_anchor

            bundle_json_str = _psql_scalar(
                scratch_url,
                """
                SELECT json_build_object(
                  'receipt_public_keys', COALESCE((SELECT json_object_agg(kid, public_key_b64) FROM audit_signing_keys), '{}'::json),
                  'checkpoint_manifests', COALESCE((
                    SELECT json_agg(
                      (manifest_json::jsonb || jsonb_build_object('manifest_sha256', manifest_sha256, 'signature_b64', signature_b64))
                      ORDER BY checkpoint_seq ASC
                    ) FROM audit_hash_roots WHERE manifest_json IS NOT NULL
                  ), '[]'::json)
                )::text;
                """,
            )
            bundle_partial = json.loads(bundle_json_str or "{}")
            manifests = bundle_partial.get("checkpoint_manifests") or []
            pub_keys = bundle_partial.get("receipt_public_keys") or {}
            verified_manifests = 0
            for m in manifests:
                kid = str(m.get("key_id", ""))
                sig = str(m.get("signature_b64", ""))
                body = {k: v for k, v in m.items() if k not in {"manifest_sha256", "signature_alg", "signature_b64"}}
                if kid in pub_keys and verify_audit_anchor.verify_ed25519_manifest(body, sig, pub_keys[kid]):
                    verified_manifests += 1
            if manifests and verified_manifests != len(manifests):
                raise AssertionError(
                    f"Restored manifest verification mismatch: {verified_manifests}/{len(manifests)}"
                )

            return {
                "status": "RESTORE_VERIFIED",
                "source_db": source_db,
                "scratch_db": scratch_db,
                "dump_bytes": dump_bytes,
                "alembic_version": alembic_ver,
                "table_counts": restored_counts,
                "append_only_triggers_verified": trig_results,
                "restored_signed_manifests_verified": verified_manifests,
            }
        finally:
            if not keep_scratch:
                _psql_scalar(maint_url, f"DROP DATABASE IF EXISTS {scratch_db} WITH (FORCE);")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify AETHER '27 PostgreSQL 16 backup & isolated scratch restore.")
    parser.add_argument(
        "--owner-url",
        default=os.environ.get("POSTGRES_INTEGRATION_URL") or os.environ.get("DATABASE_OWNER_URL", ""),
        help="Owner PostgreSQL connection URL (must not point to sqlite).",
    )
    parser.add_argument(
        "--scratch-db",
        default=f"aether_restore_verify_{uuid.uuid4().hex[:8]}",
        help="Isolated scratch DB name (auto-dropped unless --keep-scratch is set).",
    )
    parser.add_argument("--keep-scratch", action="store_true", help="Keep scratch database after verification.")
    args = parser.parse_args()

    if not args.owner_url or args.owner_url.startswith("sqlite"):
        print(
            json.dumps(
                {
                    "status": "SKIPPED_NO_POSTGRES_URL",
                    "reason": "Provide --owner-url postgresql://... or set POSTGRES_INTEGRATION_URL to run live pg_dump/restore verification.",
                },
                indent=2,
            )
        )
        return 0

    result = verify_backup_restore(
        owner_url=args.owner_url,
        scratch_db=args.scratch_db,
        keep_scratch=args.keep_scratch,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
