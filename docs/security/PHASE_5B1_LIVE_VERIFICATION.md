# Phase 5B.1 Live External GCS WORM Anchor Verification Report

**Assessment Date:** 2027-01-02  
**Target Branch / Baseline:** `main` (`c9cbca2` + `scripts/verify_audit_anchor.py` `--manifest`+`--proof` and root-claim tamper fix)  
**External Cloud Verification Status:** **PENDING (Credentials & Pre-Provisioned Test Bucket Not Present)**

> [!IMPORTANT]
> Per Phase 5B.1 non-destructive safety rules, this execution **did not** create, modify, or lock any cloud bucket retention policy, and kept `AUDIT_ANCHOR_PROVIDER=local_simulated` active. External storage WORM behavior was verified via contract tests (`_FakeGcsBucket` / `_FakeGcsClient`), dry-run configuration checks, and the standalone zero-ORM verifier CLI (`scripts/verify_audit_anchor.py`). Live cloud execution awaits an operator-provisioned bucket and credentials.

---

## 1. Environment & Credential Inspection Results

Checked process environment, local `.env`, CLI binaries, and standard GCP ADC paths without printing any secret values:

| Check | Result |
|---|---|
| `GOOGLE_APPLICATION_CREDENTIALS` | `[UNSET]` |
| `CLOUDSDK_CONFIG` | `[UNSET]` |
| `GCP_PROJECT` / `GOOGLE_CLOUD_PROJECT` | `[UNSET]` |
| `AUDIT_ANCHOR_PROVIDER` | `[UNSET]` (default `local_simulated`) |
| `AUDIT_ANCHOR_GCS_BUCKET` | `[UNSET]` |
| `AUDIT_ANCHOR_GCS_REGION` | `[UNSET]` (default `asia-south1`) |
| `AETHER_RUN_LIVE_GCS_ANCHOR_TEST` | `[UNSET]` |
| Windows ADC JSON (`%APPDATA%\gcloud\application_default_credentials.json`) | `False` (absent) |
| `gcloud` CLI on `PATH` | `NOT_FOUND` |
| `.env` live GCP / GCS / Gemini settings | None configured |

**Conclusion:** Conditions 1–5 of live GCS validation are not met in the current environment (`GCS_CREDENTIALS_UNAVAILABLE`, `GCS_BUCKET_UNCONFIGURED`). Live GCS bucket writes were **not** executed and live WORM verification is explicitly recorded as **PENDING**.

---

## 2. Executed Dry-Run Configuration & Contract Verification Commands

### A. Provider Contract & Fault Suite (`services/api/tests/test_external_anchoring.py`)
Command run:
```powershell
$env:APP_ENV="test"; $env:DEMO_MODE_ENABLED="true"; $env:REDIS_MEMORY_FALLBACK="true"
.\.venv\Scripts\python.exe -m pytest -v services/api/tests/test_external_anchoring.py
```
Observed output:
- `test_deterministic_merkle_tree_odd_even_domain_and_proof_tamper` — **PASSED**
- `test_pii_free_manifest_guard_rejects_identifiers_and_allows_hex_digests` — **PASSED**
- `test_gcs_worm_adapter_upload_readback_idempotency_and_faults` — **PASSED** (verifies mocked `if_generation_match=0`, duplicate idempotent retry, equivocation conflict detection, corrupted download rejection, generation mismatch rejection, unlocked bucket retention fail-closed `UNLOCKED_RETENTION`, short locked retention fail-closed `< 2555 days`, and valid `OBJECT_LOCKED` retention without ever invoking `lock_retention_policy()` or `patch()`)
- `test_export_standalone_cli_verification_key_rotation_and_tamper_detection` — **PASSED**
- `test_async_worker_retry_exhaustion_admin_dlq_recovery_and_consent_isolation` — **PASSED**
- `test_optional_live_gcs_worm_config_validation` — **SKIPPED** (`Opt-in live GCS WORM integration test disabled (requires preconfigured locked bucket & ADC).`)
- **Summary:** `5 passed, 1 skipped in 32.41s`

### B. Provider & CLI Dry-Run Configuration Checks
1. Internal provider registry dry-run:
```text
LOCAL: {"provider": "local_simulated", "configured": true, "external_worm_capable": false, "environment": "test", "note": "Local simulated anchoring active; does NOT provide external third-party WORM immutability."}
GCS_DRYRUN: {"provider": "gcs_worm", "configured": false, "bucket": "unprovisioned-test-bucket", "region_matches": false, "worm_locked": false, "error_code": "GCS_CREDENTIALS_UNAVAILABLE", "error": "Google Cloud Storage ADC/credentials unavailable (DefaultCredentialsError)."}
```
2. Standalone zero-ORM CLI dry-run:
```powershell
.\.venv\Scripts\python.exe scripts/verify_audit_anchor.py --validate-config --gcs-bucket unprovisioned-test-bucket --region asia-south1
```
Output (`exit code = 1`):
```json
{
  "configured": false,
  "error": "DefaultCredentialsError: Your default credentials were not found. To set up Application Default Credentials, see https://cloud.google.com/docs/authentication/external/set-up-adc for more information."
}
```

### C. Standalone Verifier 10-Step Synthetic Matrix (`scripts/verify_audit_anchor.py`)
Exercised synthetic signed checkpoint envelope + Merkle proof (`--manifest` + `--proof`) completely independent of ORM/SQLAlchemy/FastAPI (verified after tightening `verify_export_bundle` to reject `proof_entry.merkle_root` mismatches and accept raw manifests paired with standalone proofs):

| Case | Exit Code | Overall Status | `signature_valid` | `merkle_proof_valid` | `external_object_verified` | `worm_retention_verified` |
|---|---:|---|---:|---:|---:|---:|
| Original proof offline | `0` | `CRYPTOGRAPHICALLY_VALID_LOCAL_ONLY` | `true` | `true` | `false` | `false` |
| Tampered manifest (`covered_event_count`) | `1` | `FAILED` | `false` | `false` | `false` | `false` |
| Tampered proof claimed `merkle_root` | `1` | `FAILED` | `true` | `false` | `false` | `false` |
| Tampered proof `proof_steps` sibling | `1` | `FAILED` | `true` | `false` | `false` | `false` |
| Wrong public key (`--public-key`) | `1` | `FAILED` | `false` | `true` | `false` | `false` |
| `--fetch-external` without cloud creds/object | `1` | `FAILED` | `true` | `true` | `false` | `false` |

---

## 3. Operator Setup Checklist (When Ready for Live GCS WORM Verification)

To transition Phase 5B.1 from **PENDING** to **LIVE VERIFIED** using an approved non-production test bucket (preserving all production safeguards):

1. **Provision Isolated Test Bucket in India (`asia-south1` or `asia-south2`):**
   - Enable **Object Retention Lock** (`--enable-object-retention` on bucket creation) for reversible per-test-object testing (e.g., 1–7 day short unlocked/locked test retention explicitly approved for test prefixes), **OR** designate a dedicated non-production Bucket-Lock test bucket (`retention_policy_locked=true`) whose retention expiry (e.g., `+2555 days` for 7-year test parity, or explicitly documented test retention window with `AUDIT_ANCHOR_MIN_RETENTION_DAYS`) is approved.
   - Confirm uniform bucket-level access, versioning disabled/not overriding WORM, and minimal IAM (`storage.buckets.get`, `storage.objects.get`, `storage.objects.create` only — **no** `storage.objects.delete`, `storage.buckets.update`, or `storage.buckets.setIamPolicy`).
2. **Authenticate Without Embedding Secrets:**
   - Local operator test: authenticate ADC via `gcloud auth application-default login` or dedicated short-lived Workload Identity / service account JSON pointed by `GOOGLE_APPLICATION_CREDENTIALS` outside Git.
   - CI opt-in workflow: configure Workload Identity Federation OIDC (`google-github-actions/auth@v2`) inside an explicitly gated `workflow_dispatch` job — never run paid cloud tests automatically on untrusted PRs.
3. **Run Read-Only Config Validation First (Must Return Exit `0`):**
```powershell
.\.venv\Scripts\python.exe .\scripts\verify_audit_anchor.py --validate-config `
  --gcs-bucket <approved-test-bucket> `
  --region asia-south1 `
  --min-retention-days 2555
```
4. **Run Opt-In Live Synthetic Integration Verification:**
```powershell
$env:AETHER_RUN_LIVE_GCS_ANCHOR_TEST="1"
$env:AUDIT_ANCHOR_PROVIDER="gcs_worm"
$env:AUDIT_ANCHOR_GCS_BUCKET="<approved-test-bucket>"
$env:AUDIT_ANCHOR_GCS_REGION="asia-south1"
.\.venv\Scripts\python.exe -m pytest -v services/api/tests/test_external_anchoring.py -k test_optional_live_gcs_worm_config_validation
```
5. **Verify Live Read-Back + Tamper Detection Independently:**
   - Submit one synthetic non-PII manifest via `GcsWormAnchorProvider.submit_and_verify(...)` using `if_generation_match=0`.
   - Record object URI, generation ID, metageneration, `retention_mode`, and `retention_expires_at` (expected earliest cleanup date). **Never attempt deletion before `retention_expires_at`.**
   - Verify with `scripts/verify_audit_anchor.py --manifest <...> --proof <...> --fetch-external` returning `EXTERNALLY_WORM_VERIFIED` (`exit 0`), then verify a locally modified copy returns `FAILED` (`exit 1`).

---

## 4. Safe Defaults Preserved

- `.env.example`, `docker-compose.yml`, and CI standard jobs keep `AUDIT_ANCHOR_PROVIDER=local_simulated`.
- Citizen Screen 4 ([history/page.tsx](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/apps/citizen-web/src/app/history/page.tsx)) and Admin Console ([admin-web/src/app/page.tsx](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/apps/admin-web/src/app/page.tsx)) display `SIMULATED_LOCAL` (`external_worm_verified: false`), never external WORM compliance.
