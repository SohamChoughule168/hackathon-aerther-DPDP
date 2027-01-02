"""Deterministic, domain-separated Merkle checkpoint tree and PII-free manifest construction."""
from __future__ import annotations

import hashlib
import hmac
import re
from typing import Any

from app.core.pii_guard import scrub_text_pii
from app.core.security import canonical_json_bytes, sha256_hex


MERKLE_VERSION = "aether-merkle-v1"
MANIFEST_SCHEMA_VERSION = "1.0.0"
HASH_ALGORITHM = "SHA-256"
GENESIS_CHECKPOINT_HASH = "GENESIS:AETHER:CHECKPOINT:v1"

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE)
_ALLOWED_MANIFEST_TOP_KEYS = {
    "schema_version",
    "checkpoint_id",
    "checkpoint_seq",
    "merkle_root",
    "hash_algorithm",
    "merkle_construction_version",
    "covered_event_count",
    "sequence_range",
    "previous_checkpoint_hash",
    "created_at",
    "key_id",
    "environment",
    "provider_metadata",
}
_CRYPTO_OR_FORMAT_FIELDS = {
    "merkle_root",
    "previous_checkpoint_hash",
    "checkpoint_id",
    "manifest_sha256",
    "created_at",
}
_FORBIDDEN_MANIFEST_KEYS = {
    "user_id",
    "phone",
    "phone_hash",
    "aadhaar",
    "pan",
    "email",
    "bank_account",
    "account_number",
    "notice_snapshot",
    "full_notice_text",
    "audit_events",
    "pairwise_subject_id",
    "fiduciary_slug",
    "private_key",
    "private_b64",
}


class AuditPiiLeakageError(ValueError):
    """Raised fail-closed whenever PII or disallowed identifier keys appear in external anchor data."""


def compute_empty_merkle_root() -> str:
    return hashlib.sha256(b"AETHER:MERKLE:EMPTY:v1").hexdigest()


def compute_merkle_leaf_hash(
    *,
    user_id: str,
    user_chain_seq: int,
    global_seq: int,
    event_hash: str,
) -> str:
    """Compute domain-separated leaf commitment binding citizen identity, chain seq, global seq, and event hash."""
    if not _HEX64_RE.match(event_hash):
        raise ValueError("event_hash must be a lowercase 64-char SHA-256 hex digest.")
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
    """Compute domain-separated internal node hash preventing leaf/node second-preimage ambiguity."""
    if not (_HEX64_RE.match(left_hex) and _HEX64_RE.match(right_hex)):
        raise ValueError("Child hashes must be lowercase 64-char SHA-256 hex strings.")
    return hashlib.sha256(
        b"AETHER:MERKLE:NODE:v1:" + bytes.fromhex(left_hex) + bytes.fromhex(right_hex)
    ).hexdigest()


def build_merkle_tree(leaf_hashes: list[str]) -> tuple[str, list[list[str]]]:
    """Construct an RFC-6962-style binary Merkle tree promoting odd trailing nodes without duplication."""
    if not leaf_hashes:
        return compute_empty_merkle_root(), [[]]
    seen: set[str] = set()
    for lh in leaf_hashes:
        if not _HEX64_RE.match(lh):
            raise ValueError("Invalid 64-char hex leaf hash.")
        if lh in seen:
            raise ValueError("Duplicate Merkle leaf hashes are prohibited.")
        seen.add(lh)

    levels: list[list[str]] = [list(leaf_hashes)]
    current = list(leaf_hashes)
    while len(current) > 1:
        nxt: list[str] = []
        i = 0
        while i < len(current):
            if i + 1 < len(current):
                nxt.append(compute_merkle_parent_hash(current[i], current[i + 1]))
            else:
                # Odd node promotion prevents CVE-2012-2459 trailing-node duplication collisions
                nxt.append(current[i])
            i += 2
        levels.append(nxt)
        current = nxt
    return current[0], levels


def generate_inclusion_proof(leaf_hashes: list[str], leaf_index: int) -> list[dict[str, str]]:
    """Build bottom-up Merkle inclusion proof for leaf_index."""
    if not leaf_hashes:
        raise ValueError("Cannot generate inclusion proof for empty tree.")
    if leaf_index < 0 or leaf_index >= len(leaf_hashes):
        raise IndexError("leaf_index out of range.")
    _, levels = build_merkle_tree(leaf_hashes)
    proof: list[dict[str, str]] = []
    idx = leaf_index
    for level in levels[:-1]:
        if idx % 2 == 0:
            if idx + 1 < len(level):
                proof.append({"position": "right", "sibling_hash": level[idx + 1]})
        else:
            proof.append({"position": "left", "sibling_hash": level[idx - 1]})
        idx //= 2
    return proof


def verify_inclusion_proof(
    *,
    leaf_hash: str,
    leaf_index: int,
    total_leaves: int,
    proof_steps: list[dict[str, str]],
    expected_root: str,
) -> bool:
    """Verify leaf inclusion strictly respecting tree geometry and odd-node promotion."""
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
                    sib = str(step.get("sibling_hash", ""))
                    cur = compute_merkle_parent_hash(cur, sib)
                    step_cursor += 1
            else:
                if step_cursor >= len(proof_steps):
                    return False
                step = proof_steps[step_cursor]
                if step.get("position") != "left":
                    return False
                sib = str(step.get("sibling_hash", ""))
                cur = compute_merkle_parent_hash(sib, cur)
                step_cursor += 1
            idx //= 2
            level_size = (level_size + 1) // 2
    except ValueError:
        return False

    if step_cursor != len(proof_steps):
        return False
    return hmac.compare_digest(cur, expected_root)


def compute_manifest_sha256(manifest: dict[str, Any]) -> str:
    """Domain-separated hash of a canonical checkpoint manifest."""
    return sha256_hex(b"AETHER:CHECKPOINT:v1:" + canonical_json_bytes(manifest))


def build_checkpoint_manifest(
    *,
    checkpoint_id: str,
    checkpoint_seq: int,
    merkle_root: str,
    covered_event_count: int,
    from_global_seq: int,
    to_global_seq: int,
    previous_checkpoint_hash: str | None,
    created_at_iso: str,
    key_id: str,
    environment: str,
    provider_name: str,
) -> dict[str, Any]:
    """Assemble strictly non-PII canonical checkpoint manifest per Phase 5B Section 4."""
    return {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "checkpoint_id": checkpoint_id,
        "checkpoint_seq": int(checkpoint_seq),
        "merkle_root": merkle_root,
        "hash_algorithm": HASH_ALGORITHM,
        "merkle_construction_version": MERKLE_VERSION,
        "covered_event_count": int(covered_event_count),
        "sequence_range": {
            "from_global_seq": int(from_global_seq),
            "to_global_seq": int(to_global_seq),
        },
        "previous_checkpoint_hash": previous_checkpoint_hash or GENESIS_CHECKPOINT_HASH,
        "created_at": created_at_iso,
        "key_id": key_id,
        "environment": environment,
        "provider_metadata": {
            "provider_name": provider_name,
        },
    }


def _validate_crypto_field(key: str, val: str, path: str) -> None:
    if key == "merkle_root":
        if not _HEX64_RE.match(val):
            raise AuditPiiLeakageError(f"Non-hex value in {path}.")
    elif key == "previous_checkpoint_hash":
        if val != GENESIS_CHECKPOINT_HASH and not _HEX64_RE.match(val):
            raise AuditPiiLeakageError(f"Invalid checkpoint hash format in {path}.")
    elif key == "checkpoint_id":
        if not _UUID_RE.match(val):
            raise AuditPiiLeakageError(f"Non-UUID opaque checkpoint_id in {path}.")


def _scan_forbidden_keys_and_pii(
    obj: Any, path: str = "$", *, enforce_manifest_allowlist: bool = False
) -> None:
    if isinstance(obj, dict):
        if enforce_manifest_allowlist and path == "$manifest":
            unknown = set(obj.keys()) - _ALLOWED_MANIFEST_TOP_KEYS
            if unknown:
                raise AuditPiiLeakageError(
                    f"Disallowed top-level manifest keys detected: {sorted(unknown)}"
                )
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in _FORBIDDEN_MANIFEST_KEYS:
                raise AuditPiiLeakageError(
                    f"Disallowed sensitive/identifiable key '{k}' detected at {path}."
                )
            if isinstance(v, str) and kl in _CRYPTO_OR_FORMAT_FIELDS:
                _validate_crypto_field(kl, v, f"{path}.{k}")
                continue
            _scan_forbidden_keys_and_pii(
                v, f"{path}.{k}", enforce_manifest_allowlist=False
            )
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _scan_forbidden_keys_and_pii(item, f"{path}[{idx}]")
    elif isinstance(obj, str):
        _, counts = scrub_text_pii(obj)
        if counts:
            raise AuditPiiLeakageError(
                f"Potential PII ({','.join(sorted(counts))}) detected inside external anchor field {path}."
            )


def assert_manifest_pii_free(
    manifest: dict[str, Any],
    *,
    object_key: str = "",
    metadata: dict[str, str] | None = None,
) -> None:
    """Fail-closed PII & non-linkability gate enforced before any external WORM write."""
    _scan_forbidden_keys_and_pii(manifest, "$manifest", enforce_manifest_allowlist=True)
    if object_key:
        for seg in object_key.replace("\\", "/").split("/"):
            if seg.startswith("seq-"):
                continue
            _, seg_counts = scrub_text_pii(seg)
            if seg_counts or re.search(
                r"(?:^|[._-])(user|phone|aadhaar|pan|email)(?:$|[._-])", seg.lower()
            ):
                raise AuditPiiLeakageError("Disallowed identifiable string in external object_key.")
    if metadata:
        _scan_forbidden_keys_and_pii(metadata, "$metadata")
