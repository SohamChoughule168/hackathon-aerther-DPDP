# Audit Anchor Trust Model & Verification Boundaries — AETHER '27 (Phase 5B)

**Document Status:** Phase 5B Security Threat & Trust Analysis
**Last Updated:** 2027-01-02
**Related Components:** [AUDIT_ANCHOR_PROVIDER_ASSESSMENT.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/security/AUDIT_ANCHOR_PROVIDER_ASSESSMENT.md), [EXTERNAL_AUDIT_ANCHOR_ARCHITECTURE.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/security/EXTERNAL_AUDIT_ANCHOR_ARCHITECTURE.md)

---

## 1. Trust Boundary Comparison: Before vs. With Verified External WORM

| Threat / Attack Scenario | Internal DB + Software Ed25519 Only (`SIMULATED_LOCAL`) | With Independently Verified External WORM (`EXTERNAL_WORM_VERIFIED`) |
|---|---|---|
| **Post-hoc DB owner tamper** (`DISABLE TRIGGER` + rewrite history) | Detected only if citizen saved an older export JSON beforehand. | **Detected by standalone verifier (`scripts/verify_audit_anchor.py`)** comparing rewritten chain against immutable WORM manifest in locked GCS bucket. |
| **DB + Application Signing Key Compromise (Retroactive History Forgery)** | Attacker can rewrite `audit_events`, recompute hashes, and re-sign new manifests in local DB. | **Historical checkpoints prior to compromise remain immutable in WORM** (`if_generation_match=0` + locked retention prevents overwriting old objects; key rotation & `previous_checkpoint_hash` detect forks). |
| **Checkpoint Equivocation (Serving User A vs User B Different Trees for Same `checkpoint_seq`)** | Possible inside a compromised database alone. | Mitigated by deterministic object key (`seq-{seq:012d}-{id}.json`), `if_generation_match=0` fail-closed conflict handling (`ANCHOR_EQUIVOCATION_DETECTED`), and monotonic checkpoint hash chain. |
| **Compromised Key Signing Bad Events *At Creation Time*** | Not prevented by WORM alone. | **Still requires independent KMS/HSM separation** (`AuditManifestSigner` supports future KMS upgrade) and operator key revocation; accurately disclosed as software-signer trust level (`DEV_SOFTWARE_KEY` / `ENV_MANAGED_ED25519`). |

---

## 2. Explicit Scope of Cryptographic Proof

### What Verified Exports Prove
1. Integrity and contiguous ordering of the citizen's per-user SHA-256 chain (`user_chain_seq = 1..n`).
2. Binding between each `AuditEvent` and a domain-separated leaf inside a Merkle checkpoint via `MerkleProofBundle`.
3. Authenticity of signed checkpoint manifests under historical/active Ed25519 public keys (`receipt_public_keys` / `signing_keys_metadata`).
4. **Only when `external_worm_verified == true` (`--fetch-external` or verified `EXTERNAL_WORM_VERIFIED`):** Exact byte equality, immutable server object `generation`, and active Bucket/Object WORM lock in external cloud storage.

### What Even Verified WORM Does NOT Prove
- **NOT legal DPDP compliance or Consent Manager registration** (Rule 4 / First Schedule registration requires institutional/regulatory clearance beyond storage architecture).
- **NOT physical data erasure inside real corporate databases** (Reliance, BEST, and Tata remain simulated fiduciaries).
- **Local vs External Truthfulness:** `SIMULATED_LOCAL` checkpoints verify local cryptographic continuity **only** and explicitly report `external_worm_verified: false` in API payloads, citizen Screen 4 badges, JSON/PDF exports, and CLI verifier output (`CRYPTOGRAPHICALLY_VALID_LOCAL_ONLY`). Never claim `"VERIFIED"` for external storage when checks ran offline or against local simulation.

---

## 3. Signing Key Lifecycle & Trust Disclosure

- Private Ed25519 signing keys reside strictly in backend environment variables (or future KMS/HSM implementing `AuditManifestSigner`) and **never** enter PostgreSQL tables, Docker images, Git commits, or frontend bundles.
- `audit_signing_keys` retains public verification metadata only (`kid`, `public_key_b64`, `signer_type`, `trust_level`, `status ∈ {'ACTIVE', 'RETIRED_VERIFY_ONLY', 'REVOKED'}`).
- Old keys move to `RETIRED_VERIFY_ONLY` upon rotation so historical receipts and older WORM manifests continue verifying cleanly (`AuditExportJson.receipt_public_keys`).
- Software Ed25519 keys are explicitly labeled `DEV_SOFTWARE_KEY` or `ENV_MANAGED_ED25519` — never mislabeled KMS/HSM-backed.

---

## 4. Residual Metadata Leakage & Linkability Assessment

- **What Leaks to Bucket Observers:** Object count, aggregate `covered_event_count` per checkpoint, checkpoint cadence timestamps, `environment`, and `key_id` — which reveal coarse **platform transaction volume**, not citizen identity.
- **What Leaks Inside Citizen `MerkleProofBundle` Siblings:** 32-byte SHA-256 sibling node digests (`AETHER:MERKLE:NODE:v1:`) along the inclusion path; because every leaf commits to random-UUID `user_id` + opaque `event_hash`, siblings reveal zero other citizens' identities, companies, or actions.
- **Object Path Non-Linkability:** External object names use `seq-{checkpoint_seq:012d}-{checkpoint_id}.json` containing zero `user_id` or `phone_hash` segments.
