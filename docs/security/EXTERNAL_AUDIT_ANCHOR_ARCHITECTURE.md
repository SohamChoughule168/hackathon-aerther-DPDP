# External Audit Anchor Architecture — AETHER '27 (Phase 5B)

**Document Status:** Phase 5B Technical Architecture
**Last Updated:** 2027-01-02
**Primary Source Code:**
- [merkle.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/audit/merkle.py)
- [signer.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/audit/signer.py)
- [anchor_provider.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/audit/anchor_provider.py)
- [audit/service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/audit/service.py)
- [worker.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/worker.py)
- [verify_audit_anchor.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/scripts/verify_audit_anchor.py)
- [0004_phase5b_external_anchoring.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/alembic/versions/0004_phase5b_external_anchoring.py)

---

## 1. End-to-End Anchoring & Verification Flow

```mermaid
flowchart TD
    E["AuditEvent Committed (Per-User SHA-256 Chain)"] --> SEAL["seal_global_merkle_checkpoint (Lock AuditChainState 'global')"]
    SEAL --> LEAF["Assign Gapless global_seq + Domain-Separated Leaf Hash (AETHER:MERKLE:LEAF:v1)"]
    LEAF --> TREE["Deterministic Binary Merkle Root (Odd Nodes Promoted, Duplicate Leaves Rejected)"]
    TREE --> MAN["Build Canonical PII-Free Manifest + Assert assert_manifest_pii_free()"]
    MAN --> SIG["Sign Manifest (AETHER:MANIFEST_SIG:v1 via AuditManifestSigner / Ed25519)"]
    SIG --> DB["Insert Immutable AuditHashRoot + AuditCheckpointLeaves + Queue AuditAnchorDelivery"]
    DB --> MODE{"AUDIT_ANCHOR_PROVIDER"}
    MODE -- "local_simulated" --> SIM["SIMULATED_LOCAL (Offline Demo; external_worm_verified=false)"]
    MODE -- "gcs_worm" --> PND["EXTERNAL_WORM_PENDING"]
    PND --> WRK["Outbox & Anchor Worker (FOR UPDATE SKIP LOCKED + Backoff + Jitter)"]
    WRK --> GCS["GCS Conditional Create (if_generation_match=0) on Pre-Locked WORM Bucket"]
    GCS --> READ["Mandatory Read-Back Byte Digest + Generation + Retention Lock Inspection"]
    READ --> VER{"Matches Bytes & Locked Retention?"}
    VER -- "Yes" --> OK["EXTERNAL_WORM_VERIFIED (verified_at, object_generation, retention_expires_at)"]
    VER -- "No / Timeout" --> FAIL["ANCHOR_FAILED or ANCHOR_VERIFICATION_FAILED (Consent History Unaffected)"]
```

---

## 2. Cryptographic Constructions & Domain Separation

All hashes use lowercase 64-character SHA-256 hex over deterministic canonical JSON (`sort_keys=True, separators=(",", ":"), ensure_ascii=False`):

| Artifact | Domain Prefix / Construction | Anti-Attack Property |
|---|---|---|
| **Merkle Empty Root** | `SHA256("AETHER:MERKLE:EMPTY:v1")` | Distinct from any valid leaf or parent hash |
| **Merkle Leaf Hash** | `SHA256("AETHER:MERKLE:LEAF:v1:" || canonical({"v":"aether-merkle-v1", "user_id": ..., "user_chain_seq": ..., "global_seq": ..., "event_hash": ...}))` | Commits citizen ID, per-user seq, gapless global seq, and event digest; blocks cross-user substitution, reordering, and silent gaps |
| **Merkle Internal Node** | `SHA256("AETHER:MERKLE:NODE:v1:" || bytes(left) || bytes(right))` | Prevents second-preimage / leaf-as-node confusion (RFC 6962 discipline) |
| **Odd Trailing Node Rule** | Carried upward unchanged (promoted) without duplicating `[last, last]` | Prevents trailing-leaf duplication collisions (CVE-2012-2459) |
| **Checkpoint Manifest Hash** | `SHA256("AETHER:CHECKPOINT:v1:" || canonical(manifest))` | Prevents cross-protocol hash reuse |
| **Manifest Ed25519 Signature** | `Ed25519.sign("AETHER:MANIFEST_SIG:v1:" || canonical(manifest))` | Separates checkpoint manifest signatures from consent receipt signatures (`receipt_version="2.1.0"`) |
| **Checkpoint Chain Linkage** | `previous_checkpoint_hash = "GENESIS:AETHER:CHECKPOINT:v1"` (seq 1) or prior checkpoint `manifest_sha256` | Forms linear checkpoint chain blocking history replacement or forks |

---

## 3. PostgreSQL Least-Privilege & Append-Only Separation (`0004`)

Because existing `audit_hash_roots` prohibits `UPDATE` and `DELETE` for runtime role `aether_app`, Phase 5B separates immutable facts from mutable delivery telemetry:
- **Immutable Append-Only (`SELECT, INSERT` only for `aether_app`):** `audit_events`, `consent_notices`, `consent_receipts`, `audit_hash_roots`, `audit_checkpoint_leaves` (triggers + role grants reject `UPDATE`/`DELETE`/`TRUNCATE`).
- **Mutable Operational State (`SELECT, INSERT, UPDATE`; `DELETE` revoked):**
  - `audit_chain_state` (`id="global"` row locked with `FOR UPDATE` on checkpoint sealing to guarantee gapless `checkpoint_seq` and `global_seq`).
  - `audit_anchor_deliveries` (queued & processed via `SELECT ... FOR UPDATE SKIP LOCKED`, recording `object_generation`, `retention_mode`, `retention_expires_at`, attempts, and sanitized errors without ever mutating `audit_hash_roots`).
  - `audit_signing_keys` (**public keys ONLY** — stores `kid`, `public_key_b64`, `signer_type`, `trust_level`, `status ∈ {'ACTIVE','RETIRED_VERIFY_ONLY','REVOKED'}`).
- **Simulator Schema (`simulator`):** Role `sim_app` has zero permissions on any public table including Phase 5B tables.

---

## 4. Non-PII Manifest & Object Key Contract

- **Object Key Format:** `{AUDIT_ANCHOR_GCS_PREFIX}/v1/{environment}/checkpoints/seq-{checkpoint_seq:012d}-{checkpoint_id}.json`
- **Fail-Closed Pre-Upload Gate (`assert_manifest_pii_free`):**
  - Validates exact allow-listed manifest top keys (`schema_version`, `checkpoint_id`, `checkpoint_seq`, `merkle_root`, `hash_algorithm`, `merkle_construction_version`, `covered_event_count`, `sequence_range`, `previous_checkpoint_hash`, `created_at`, `key_id`, `environment`, `provider_metadata`).
  - Rejects `user_id`, `phone_hash`, raw notices, fiduciary slugs, or PII patterns anywhere in manifest, object path segments, or GCS custom metadata before network I/O.
  - Per-user inclusion proofs (`MerkleProofBundle`) are returned **only** inside authenticated citizen `/api/audit/events/{id}/proof` or `/api/audit/export/{user_id}` responses—never uploaded externally.
