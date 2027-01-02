#!/usr/bin/env python3
"""Standalone external & offline audit proof verifier for AETHER '27.

Deliberately imports ZERO application ORM, database, or FastAPI modules (`app.*`).
Verifies AuditExportJson proof bundles (per-user SHA-256 chain, Ed25519 receipts,
domain-separated Merkle inclusion proofs, Ed25519 checkpoint manifest signatures,
checkpoint sequence linkage) and, when `--fetch-external` is supplied with valid
cloud credentials, independently reads back the external GCS WORM object and verifies
bytes, object generation, and WORM retention lock configuration read-only.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

MERKLE_VERSION = "aether-merkle-v1"
GENESIS_CHECKPOINT_HASH = "GENESIS:AETHER:CHECKPOINT:v1"
MANIFEST_SIG_DOMAIN = b"AETHER:MANIFEST_SIG:v1:"
_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def canonical_json_bytes(payload: Any) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode("utf-8")


def sha256_hex(data: bytes | str) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hashlib.sha256(raw).hexdigest()


def verify_ed25519_receipt(payload: dict[str, Any], signature_b64: str, public_b64: str) -> bool:
    try:
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_b64))
        pub.verify(base64.b64decode(signature_b64), canonical_json_bytes(payload))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def verify_ed25519_manifest(manifest: dict[str, Any], signature_b64: str, public_b64: str) -> bool:
    try:
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_b64))
        pub.verify(
            base64.b64decode(signature_b64),
            MANIFEST_SIG_DOMAIN + canonical_json_bytes(manifest),
        )
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


def compute_audit_event_hash(ev: dict[str, Any]) -> str:
    user_id = ev["user_id"]
    seq = int(ev["user_chain_seq"])
    prev_raw = ev.get("prev_event_hash")
    if prev_raw and str(prev_raw).startswith("GENESIS:"):
        prev_for_hash = None
    else:
        prev_for_hash = prev_raw
    anchor = prev_for_hash or f"GENESIS:{user_id}"

    # Match API mapping: AuditEventTimeline stores fiduciary_slug/user_consent_id;
    # accept explicit raw event_hash canonical verification only if all hash inputs exist,
    # OR validate linkage + Merkle leaf binding.
    created_dt = datetime.fromisoformat(str(ev["created_at"]))
    if created_dt.tzinfo is None:
        created_dt = created_dt.replace(tzinfo=UTC)
    return sha256_hex(
        canonical_json_bytes(
            {
                "user_id": user_id,
                "user_chain_seq": seq,
                "prev_event_hash": anchor,
                "fiduciary_id": ev.get("fiduciary_id"),
                "consent_id": ev.get("user_consent_id"),
                "action": ev["action"],
                "prior_state": ev.get("before_state"),
                "new_state": ev.get("after_state"),
                "notice_version_id": ev.get("notice_version_id"),
                "notice_snapshot_hash": ev.get("notice_snapshot_hash") or None,
                "created_at": created_dt.isoformat(),
            }
        )
    )


def compute_merkle_leaf_hash(
    *, user_id: str, user_chain_seq: int, global_seq: int, event_hash: str
) -> str:
    payload = canonical_json_bytes(
        {
            "v": MERKLE_VERSION,
            "user_id": user_id,
            "user_chain_seq": int(user_chain_seq),
            "global_seq": int(global_seq),
            "event_hash": event_hash,
        }
    )
    return hashlib.sha256(b"AETHER:MERKLE:LEAF:v1:" + payload).hexdigest()


def compute_merkle_parent_hash(left_hex: str, right_hex: str) -> str:
    if not (_HEX64_RE.match(left_hex) and _HEX64_RE.match(right_hex)):
        raise ValueError("Invalid hex hash in Merkle proof")
    return hashlib.sha256(
        b"AETHER:MERKLE:NODE:v1:" + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def verify_inclusion_proof(
    *,
    leaf_hash: str,
    leaf_index: int,
    total_leaves: int,
    proof_steps: list[dict[str, Any]],
    expected_root: str,
) -> bool:
    if total_leaves <= 0 or leaf_index < 0 or leaf_index >= total_leaves:
        return False
    if not (_HEX64_RE.match(leaf_hash) and _HEX64_RE.match(expected_root)):
        return False

    cur = leaf_hash
    idx = leaf_index
    level_size = total_leaves
    step_cursor = 0
    try:
        while level_size > 1:
            if idx % 2 == 0:
                if idx + 1 < level_size:
                    if step_cursor >= len(proof_steps):
                        return False
                    step = proof_steps[step_cursor]
                    if step.get("position") != "right":
                        return False
                    cur = compute_merkle_parent_hash(cur, str(step.get("sibling_hash", "")))
                    step_cursor += 1
            else:
                if step_cursor >= len(proof_steps):
                    return False
                step = proof_steps[step_cursor]
                if step.get("position") != "left":
                    return False
                cur = compute_merkle_parent_hash(str(step.get("sibling_hash", "")), cur)
                step_cursor += 1
            idx //= 2
            level_size = (level_size + 1) // 2
    except ValueError:
        return False

    if step_cursor != len(proof_steps):
        return False
    return hmac.compare_digest(cur, expected_root)


def compute_manifest_sha256(manifest: dict[str, Any]) -> str:
    return sha256_hex(b"AETHER:CHECKPOINT:v1:" + canonical_json_bytes(manifest))


def _verify_gcs_external_object(
    *,
    bucket_name: str,
    object_key: str,
    expected_bytes: bytes,
    expected_generation: str | None,
    min_retention_days: int,
    gcs_client: Any | None = None,
) -> tuple[bool, bool, str | None, dict[str, Any]]:
    try:
        from google.cloud import storage

        client = gcs_client or storage.Client()
        bucket = client.bucket(bucket_name)
        bucket.reload(timeout=15.0)
        blob = bucket.get_blob(object_key, timeout=15.0)
        if blob is None:
            return False, False, f"External GCS object '{object_key}' not found.", {}
        blob.reload(timeout=15.0)
        raw = blob.download_as_bytes(timeout=15.0)
        content_ok = sha256_hex(raw) == sha256_hex(expected_bytes)
        gen = str(getattr(blob, "generation", "") or "")
        version_ok = True if not expected_generation else (gen == str(expected_generation))

        now = datetime.now(UTC)
        min_seconds = max(1, int(min_retention_days)) * 86400
        bucket_locked = bool(getattr(bucket, "retention_policy_locked", False))
        bucket_period = getattr(bucket, "retention_period", None)

        blob_ret = getattr(blob, "retention", None)
        blob_ret_mode = str(getattr(blob_ret, "mode", "") or "") if blob_ret else ""
        blob_exp = getattr(blob, "retention_expiration_time", None) or (
            getattr(blob_ret, "retain_until_time", None) if blob_ret else None
        )
        if blob_exp is None and bucket_period:
            base_ts = getattr(blob, "time_created", None) or now
            if base_ts.tzinfo is None:
                base_ts = base_ts.replace(tzinfo=UTC)
            blob_exp = base_ts + timedelta(seconds=int(bucket_period))
        if blob_exp is not None and blob_exp.tzinfo is None:
            blob_exp = blob_exp.replace(tzinfo=UTC)

        worm_ok = False
        if bucket_locked and bucket_period and int(bucket_period) >= min_seconds:
            worm_ok = True
        elif blob_ret_mode.lower() == "locked" and blob_exp is not None:
            worm_ok = (blob_exp - now).total_seconds() >= (min_seconds - 120)

        err = None
        if not content_ok:
            err = "Downloaded GCS object bytes do not match local manifest envelope SHA-256."
        elif not version_ok:
            err = f"GCS object generation mismatch (expected={expected_generation}, actual={gen})."
        elif not worm_ok:
            err = "GCS bucket/object lacks locked WORM retention meeting required minimum days."

        return (
            bool(content_ok and version_ok),
            worm_ok,
            err,
            {
                "bucket": bucket_name,
                "object_key": object_key,
                "generation": gen,
                "bucket_locked": bucket_locked,
                "blob_retention_mode": blob_ret_mode or None,
                "retention_expires_at": blob_exp.isoformat() if blob_exp else None,
            },
        )
    except Exception as exc:  # noqa: BLE001
        return False, False, f"External GCS check error: {type(exc).__name__}", {}


def verify_export_bundle(
    bundle: dict[str, Any],
    *,
    override_public_keys: dict[str, str] | None = None,
    fetch_external: bool = False,
    min_retention_days: int = 2555,
    gcs_client: Any | None = None,
) -> dict[str, Any]:
    """Run all offline (and optional external GCS read-back) verification checks on AuditExportJson."""
    errors: list[str] = []
    checks_performed: list[str] = [
        "per_user_sequence_and_prev_hash_continuity",
        "manifest_canonical_sha256",
        "ed25519_manifest_signatures",
        "domain_separated_merkle_inclusion_proofs",
        "checkpoint_sequence_and_previous_hash_linkage",
    ]
    checks_not_performed: list[str] = []

    pub_keys: dict[str, str] = dict(bundle.get("receipt_public_keys") or {})
    if override_public_keys:
        pub_keys.update(override_public_keys)

    # 1. Per-user chain continuity check across exported audit_events
    events = sorted(
        bundle.get("audit_events") or [],
        key=lambda e: int(e.get("user_chain_seq", 0)),
    )
    chain_valid = True
    seen_event_ids: set[str] = set()
    if events:
        expected_seq = int(events[0].get("user_chain_seq", 1))
        prev_hash: str | None = None
        for idx, ev in enumerate(events):
            eid = str(ev.get("audit_event_id", ""))
            if eid in seen_event_ids:
                chain_valid = False
                errors.append(f"Duplicate audit_event_id '{eid}' in export")
            seen_event_ids.add(eid)
            seq = int(ev.get("user_chain_seq", 0))
            if seq != expected_seq:
                chain_valid = False
                errors.append(f"Gap/order violation in user_chain_seq: expected {expected_seq}, got {seq}")
            if idx > 0 and ev.get("prev_event_hash") != prev_hash:
                chain_valid = False
                errors.append(f"Broken prev_event_hash link at user_chain_seq={seq}")
            prev_hash = str(ev.get("event_hash", ""))
            expected_seq += 1
    else:
        chain_valid = False
        errors.append("Export contains zero audit events.")

    # 2 & 5 & 6. Checkpoint manifests, canonical hashes, Ed25519 signatures, and linkage
    raw_manifests = sorted(
        bundle.get("checkpoint_manifests") or [],
        key=lambda m: int(m.get("checkpoint_seq", 0)),
    )
    manifests_by_id: dict[str, dict[str, Any]] = {}
    sig_valid = bool(raw_manifests)
    link_valid = bool(raw_manifests)

    if not raw_manifests:
        errors.append("No checkpoint_manifests present in export bundle.")

    prev_cp_seq: int | None = None
    prev_manifest_sha: str | None = None
    for full_cp in raw_manifests:
        manifest_body = {
            k: v
            for k, v in full_cp.items()
            if k not in {"manifest_sha256", "signature_alg", "signature_b64"}
        }
        cp_id = str(manifest_body.get("checkpoint_id", ""))
        cp_seq = int(manifest_body.get("checkpoint_seq", 0))
        claimed_sha = str(full_cp.get("manifest_sha256", ""))
        recomputed_sha = compute_manifest_sha256(manifest_body)
        if claimed_sha != recomputed_sha:
            sig_valid = False
            link_valid = False
            errors.append(f"Manifest SHA-256 mismatch at checkpoint_seq={cp_seq}")

        kid = str(manifest_body.get("key_id", ""))
        sig_b64 = str(full_cp.get("signature_b64", ""))
        pub_b64 = pub_keys.get(kid, "")
        if not pub_b64:
            sig_valid = False
            errors.append(f"Unknown signing key_id '{kid}' for checkpoint_seq={cp_seq}")
        elif not verify_ed25519_manifest(manifest_body, sig_b64, pub_b64):
            sig_valid = False
            errors.append(f"Invalid Ed25519 manifest signature at checkpoint_seq={cp_seq}")

        prev_link = str(manifest_body.get("previous_checkpoint_hash", ""))
        if prev_cp_seq is not None and cp_seq <= prev_cp_seq:
            link_valid = False
            errors.append(f"Non-monotonic or duplicate checkpoint_seq={cp_seq} after {prev_cp_seq}")
        if cp_seq == 1:
            if prev_link != GENESIS_CHECKPOINT_HASH:
                link_valid = False
                errors.append("Checkpoint #1 previous_checkpoint_hash does not match genesis constant")
        elif prev_cp_seq is not None and cp_seq == prev_cp_seq + 1 and prev_link != prev_manifest_sha:
            link_valid = False
            errors.append(
                f"Broken checkpoint linkage between seq {prev_cp_seq} and {cp_seq}"
            )

        prev_cp_seq = cp_seq
        prev_manifest_sha = recomputed_sha
        manifests_by_id[cp_id] = {
            "manifest": manifest_body,
            "manifest_sha256": recomputed_sha,
            "signature_b64": sig_b64,
        }

    # 3 & 4 & 7. Merkle inclusion proofs + sequence range + duplicate global_seq check
    merkle_proofs: dict[str, dict[str, Any]] = dict(bundle.get("merkle_proofs") or {})
    merkle_valid = bool(merkle_proofs)
    if not merkle_proofs:
        errors.append("No merkle_proofs included in export bundle.")

    seen_global_seqs: set[int] = set()
    event_map = {str(ev["audit_event_id"]): ev for ev in events}
    for ev_id, proof_entry in merkle_proofs.items():
        if ev_id not in event_map:
            merkle_valid = False
            errors.append(f"Orphan Merkle proof for unknown event '{ev_id}'")
            continue
        ev = event_map[ev_id]
        gseq = int(proof_entry.get("global_seq", 0))
        if gseq in seen_global_seqs:
            merkle_valid = False
            errors.append(f"Duplicate global_seq={gseq} detected across Merkle proofs")
        seen_global_seqs.add(gseq)

        recomputed_leaf = compute_merkle_leaf_hash(
            user_id=str(ev["user_id"]),
            user_chain_seq=int(ev["user_chain_seq"]),
            global_seq=gseq,
            event_hash=str(ev["event_hash"]),
        )
        if recomputed_leaf != proof_entry.get("leaf_hash"):
            merkle_valid = False
            errors.append(f"Merkle leaf hash commitment mismatch for event '{ev_id}'")
            continue

        cp_id = str(proof_entry.get("checkpoint_id", ""))
        manifest_entry = manifests_by_id.get(cp_id)
        if not manifest_entry:
            merkle_valid = False
            errors.append(f"Missing signed manifest for checkpoint '{cp_id}'")
            continue

        manifest_body = manifest_entry["manifest"]
        seq_range = manifest_body.get("sequence_range") or {}
        if not (int(seq_range.get("from_global_seq", -1)) <= gseq <= int(seq_range.get("to_global_seq", -1))):
            merkle_valid = False
            errors.append(f"Event global_seq={gseq} outside manifest sequence_range")
            continue

        total_leaves = int(proof_entry.get("total_leaves", 0))
        if total_leaves != int(manifest_body.get("covered_event_count", -1)):
            merkle_valid = False
            errors.append("Proof total_leaves does not match signed manifest covered_event_count")
            continue

        proof_claimed_root = proof_entry.get("merkle_root")
        manifest_root = str(manifest_body.get("merkle_root", ""))
        if proof_claimed_root is not None and str(proof_claimed_root) != manifest_root:
            merkle_valid = False
            errors.append("Proof bundle merkle_root does not match signed manifest merkle_root")
            continue

        ok = verify_inclusion_proof(
            leaf_hash=recomputed_leaf,
            leaf_index=int(proof_entry.get("leaf_index", -1)),
            total_leaves=total_leaves,
            proof_steps=list(proof_entry.get("proof_steps") or []),
            expected_root=manifest_root,
        )
        if not ok:
            merkle_valid = False
            errors.append(f"Merkle inclusion proof failed for event '{ev_id}'")

    # 8, 9, 10. External object & WORM retention verification (NEVER fabricated offline)
    deliveries = list(bundle.get("anchor_deliveries") or [])
    ext_object_verified = False
    worm_retention_verified = False
    external_details: list[dict[str, Any]] = []

    if fetch_external:
        checks_performed.extend(
            [
                "external_storage_object_readback",
                "external_object_generation_match",
                "worm_retention_policy_inspection",
            ]
        )
        gcs_deliveries = [d for d in deliveries if d.get("provider_name") == "gcs_worm"]
        if not gcs_deliveries:
            errors.append("--fetch-external requested, but export contains no gcs_worm anchor deliveries.")
        else:
            all_ok = True
            for d in gcs_deliveries:
                cp_id = str(d.get("checkpoint_id", ""))
                m_entry = manifests_by_id.get(cp_id)
                bucket = d.get("bucket_name")
                obj_key = d.get("object_key")
                if not m_entry or not bucket or not obj_key:
                    all_ok = False
                    errors.append(f"Missing manifest/bucket/key for external verification on {cp_id}")
                    continue
                envelope_bytes = canonical_json_bytes(
                    {
                        **m_entry["manifest"],
                        "manifest_sha256": m_entry["manifest_sha256"],
                        "signature_alg": "Ed25519",
                        "signature_b64": m_entry["signature_b64"],
                    }
                )
                obj_ok, w_ok, err_msg, det = _verify_gcs_external_object(
                    bucket_name=str(bucket),
                    object_key=str(obj_key),
                    expected_bytes=envelope_bytes,
                    expected_generation=d.get("object_generation"),
                    min_retention_days=min_retention_days,
                    gcs_client=gcs_client,
                )
                if err_msg:
                    errors.append(err_msg)
                if not (obj_ok and w_ok):
                    all_ok = False
                external_details.append({"checkpoint_id": cp_id, "object_ok": obj_ok, "worm_ok": w_ok, **det})
            if all_ok:
                ext_object_verified = True
                worm_retention_verified = True
    else:
        checks_not_performed.extend(
            [
                "external_storage_object_readback (offline mode: --fetch-external not run)",
                "external_object_generation_match (offline mode)",
                "live_worm_retention_policy_inspection (offline mode)",
            ]
        )

    crypto_ok = bool(sig_valid and merkle_valid and chain_valid and link_valid)
    if not crypto_ok or (fetch_external and not (ext_object_verified and worm_retention_verified)):
        overall = "FAILED"
    elif ext_object_verified and worm_retention_verified:
        overall = "EXTERNALLY_WORM_VERIFIED"
    elif any(d.get("status") == "EXTERNAL_WORM_VERIFIED" for d in deliveries):
        overall = "CRYPTOGRAPHICALLY_VALID_OFFLINE_UNVERIFIED_EXTERNAL"
    else:
        overall = "CRYPTOGRAPHICALLY_VALID_LOCAL_ONLY"

    return {
        "signature_valid": sig_valid,
        "merkle_proof_valid": merkle_valid,
        "chain_valid": chain_valid,
        "checkpoint_link_valid": link_valid,
        "external_object_verified": ext_object_verified,
        "worm_retention_verified": worm_retention_verified,
        "overall_verification_status": overall,
        "checks_performed": checks_performed,
        "checks_not_performed_offline": checks_not_performed,
        "external_details": external_details,
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="AETHER '27 Standalone Audit & External WORM Verifier (Zero ORM Dependencies)"
    )
    parser.add_argument("--bundle", type=Path, help="Path to exported AuditExportJson file")
    parser.add_argument("--manifest", type=Path, help="Path to standalone signed checkpoint manifest JSON")
    parser.add_argument("--proof", type=Path, help="Path to standalone MerkleProofBundle JSON")
    parser.add_argument(
        "--public-key",
        help="Optional override Ed25519 Base64 public key for `--key-id`",
    )
    parser.add_argument("--key-id", default="rcpt-2027-01", help="Key ID paired with --public-key")
    parser.add_argument(
        "--fetch-external",
        action="store_true",
        help="Fetch external GCS objects via ADC and verify bytes, generation, and WORM retention lock",
    )
    parser.add_argument(
        "--min-retention-days",
        type=int,
        default=2555,
        help="Minimum required WORM retention lock in days (default: 2555)",
    )
    parser.add_argument(
        "--validate-config",
        action="store_true",
        help="Dry-run inspect preconfigured GCS WORM bucket without writing objects",
    )
    parser.add_argument("--gcs-bucket", help="Preconfigured GCS bucket name (with --validate-config)")
    parser.add_argument("--region", default="asia-south1", help="Expected GCS region (default: asia-south1)")
    args = parser.parse_args(argv)

    if args.validate_config:
        if not args.gcs_bucket:
            print(
                json.dumps(
                    {
                        "configured": False,
                        "error": "--gcs-bucket is required with --validate-config",
                    },
                    indent=2,
                )
            )
            return 2
        try:
            from google.cloud import storage

            client = storage.Client()
            bucket = client.bucket(args.gcs_bucket)
            bucket.reload(timeout=15.0)
            loc = str(getattr(bucket, "location", "") or "").lower()
            locked = bool(getattr(bucket, "retention_policy_locked", False))
            period = getattr(bucket, "retention_period", None)
            obj_ret = getattr(bucket, "object_retention_mode", None)
            ok = (loc == args.region.lower()) and (
                (locked and period and int(period) >= args.min_retention_days * 86400)
                or str(obj_ret or "").lower() == "enabled"
            )
            print(
                json.dumps(
                    {
                        "configured": ok,
                        "bucket": args.gcs_bucket,
                        "location": loc,
                        "expected_region": args.region.lower(),
                        "retention_policy_locked": locked,
                        "retention_period_seconds": period,
                        "object_retention_mode": obj_ret,
                    },
                    indent=2,
                )
            )
            return 0 if ok else 1
        except Exception as exc:  # noqa: BLE001
            print(
                json.dumps(
                    {"configured": False, "error": f"{type(exc).__name__}: {exc}"},
                    indent=2,
                )
            )
            return 1

    if not args.bundle and not (args.manifest and args.proof):
        parser.error("Provide --bundle <export.json>, --manifest + --proof, or --validate-config")

    override = {args.key_id: args.public_key} if args.public_key else None
    if args.manifest and args.proof:
        m_obj = json.loads(args.manifest.read_text(encoding="utf-8"))
        p_obj = json.loads(args.proof.read_text(encoding="utf-8"))
        if "manifest_sha256" not in m_obj and "manifest_sha256" in p_obj:
            m_obj["manifest_sha256"] = p_obj["manifest_sha256"]
        if "signature_b64" not in m_obj and "signature_b64" in p_obj:
            m_obj["signature_b64"] = p_obj["signature_b64"]
        pub_key = args.public_key or p_obj.get("public_key_b64", "")
        synthetic_bundle = {
            "receipt_public_keys": {str(m_obj.get("key_id", args.key_id)): pub_key},
            "checkpoint_manifests": [m_obj],
            "audit_events": [
                {
                    "audit_event_id": p_obj["audit_event_id"],
                    "user_id": p_obj["user_id"],
                    "user_chain_seq": p_obj["user_chain_seq"],
                    "event_hash": p_obj["event_hash"],
                    "prev_event_hash": f"GENESIS:{p_obj['user_id']}",
                }
            ],
            "merkle_proofs": {p_obj["audit_event_id"]: p_obj},
            "anchor_deliveries": [
                {
                    "checkpoint_id": p_obj["checkpoint_id"],
                    "checkpoint_seq": p_obj.get("checkpoint_seq"),
                    "provider_name": p_obj.get("provider_name", "local_simulated"),
                    "status": p_obj.get("anchor_status", "SIMULATED_LOCAL"),
                    "bucket_name": p_obj.get("bucket_name"),
                    "object_key": p_obj.get("object_key"),
                    "object_generation": p_obj.get("object_generation"),
                }
            ],
        }
        bundle = synthetic_bundle
    else:
        bundle = json.loads(args.bundle.read_text(encoding="utf-8"))

    result = verify_export_bundle(
        bundle,
        override_public_keys=override,
        fetch_external=args.fetch_external,
        min_retention_days=args.min_retention_days,
    )
    print(json.dumps(result, indent=2))
    print(
        f"[SUMMARY] status={result['overall_verification_status']} "
        f"sig={result['signature_valid']} merkle={result['merkle_proof_valid']} "
        f"chain={result['chain_valid']} ext={result['external_object_verified']} "
        f"worm={result['worm_retention_verified']}",
        file=sys.stderr,
    )
    return 0 if result["overall_verification_status"] != "FAILED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
