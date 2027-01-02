# Audit Anchor Failure Recovery & Incident Playbook — AETHER '27 (Phase 5B)

**Document Status:** Phase 5B Recovery Procedures
**Last Updated:** 2027-01-02

---

## 1. Non-Blocking Guarantee During Outages

Consent withdrawals (`POST /api/consents/toggle`), Section 7(a) cessation indications, fiduciary webhook dispatches, and citizen audit history (`GET /api/audit/history/{user_id}`, `GET /api/audit/export/{user_id}`) **never fail or roll back** when external WORM storage is slow or unreachable. Checkpoints remain visibly labeled **`EXTERNAL_WORM_PENDING`**, **`ANCHOR_FAILED`**, or **`ANCHOR_VERIFICATION_FAILED`** until asynchronously confirmed.

---

## 2. Failure Mode Playbooks

### Case A — Transient GCS Outage / Rate Limit (`EXTERNAL_WORM_PENDING` -> `ANCHOR_FAILED`)
- **Behavior:** Worker applies exponential backoff with jitter up to `AUDIT_ANCHOR_MAX_RETRIES` (default `5`), then stops retrying cleanly as `ANCHOR_FAILED` without spamming storage.
- **Recovery:** Once GCS health returns, operator (`AUDITOR` or `ADMIN`) triggers `POST /api/admin/audit/anchors/{delivery_id}/retry` (or via Admin UI **Retry** button). Conditional upload (`if_generation_match=0`) ensures idempotent recovery if a prior write actually succeeded before timeout.

### Case B — Missing or Unlocked WORM Retention (`ANCHOR_VERIFICATION_FAILED` / `GCS_WORM_RETENTION_NOT_CONFIGURED`)
- **Behavior:** Fail-closed check blocks verification (`external_worm_verified=false`) rather than faking compliance or modifying the bucket.
- **Recovery:** Infrastructure owner inspects bucket via `--validate-config`, applies approved retention configuration on the preconfigured bucket, and retries failed deliveries. If objects were already written under an unlocked policy, archive/re-seal or re-copy with approved `Locked` object retention per change control.

### Case C — Equivocation / Precondition Conflict (`ANCHOR_EQUIVOCATION_DETECTED`)
- **Behavior:** Triggered when `if_generation_match=0` returns `412 PreconditionFailed` AND the already-existing external object SHA-256 differs from the local manifest envelope.
- **Recovery:** Halt anchoring pipeline (`ANCHOR_VERIFICATION_FAILED`), investigate potential split-brain DB clone or unauthorized writer (`Cloud Audit Logs` for `storage.objects.create`), compare `checkpoint_seq` & `previous_checkpoint_hash` against `audit_hash_roots` and citizen exports, and rotate signing keys before resuming.

### Case D — Signing Key Compromise
1. Immediately revoke compromised `kid` in `audit_signing_keys` (`status = 'REVOKED'`, `revoked_at`, `revocation_reason`).
2. Provision new Ed25519 keypair (`kid_new`) in backend secret storage / KMS and restart services.
3. Seal a recovery checkpoint under `kid_new` linking the last verified WORM checkpoint digest (`last_checkpoint_hash`) so post-compromise checkpoints are cleanly delimited from pre-compromise WORM checkpoints.

### Case E — Database Corruption vs External WORM Recovery
1. Restore PostgreSQL from point-in-time snapshot (`WAL`).
2. Export audit bundles from the restored DB and compare `checkpoint_manifests` against immutable external GCS objects using `scripts/verify_audit_anchor.py --fetch-external`.
3. Any gap after the last externally verified `to_global_seq` is immediately bounded (`audit_checkpoint_leaves` exact sequence range).
