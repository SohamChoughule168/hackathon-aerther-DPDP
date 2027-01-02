# Audit Anchor Operations Runbook — AETHER '27 (Phase 5B)

**Audience:** Platform Engineers, DPO / Security Operators
**Last Updated:** 2027-01-02

---

## 1. Environment Configuration (`local_simulated` vs `gcs_worm`)

### Default Offline / Hackathon Mode (Safe Default)
```env
AUDIT_ANCHOR_PROVIDER=local_simulated
AUDIT_ANCHOR_BATCH_SIZE=1
AUDIT_ANCHOR_REQUIRE_LOCKED_RETENTION=true
AUDIT_ANCHOR_MIN_RETENTION_DAYS=2555
```
- Seals authentic global Merkle checkpoints (`AuditHashRoot` + `AuditCheckpointLeaf` + `AuditAnchorDelivery`) in PostgreSQL/SQLite.
- Accurately reports `SIMULATED_LOCAL` and `external_worm_verified=false`.

### Production External GCS WORM Mode (Operator-Provisioned Prerequisites Only)
> [!CAUTION]
> **Do NOT enable auto-locking scripts.** Provision and review the retention policy on the GCS bucket separately via approved Terraform / GCP Console change control before connecting the API.

1. Pre-provision single-region bucket in India (`asia-south1` Mumbai or `asia-south2` Delhi) with **Bucket Lock** (`>= 2555 days` locked retention) or **Object Retention Lock** (`Enabled`).
2. Grant minimal runtime Service Account permissions via Workload Identity / ADC:
   - Writer (`api` / `outbox-worker`): `storage.objects.create`, `storage.objects.get`, `storage.buckets.get` (do **not** grant `storage.objects.delete`, `storage.buckets.update`, or `storage.buckets.setIamPolicy`).
   - Independent Auditor (`verify_audit_anchor.py`): read-only `storage.objects.get`, `storage.buckets.get`.
3. Configure `.env`:
```env
AUDIT_ANCHOR_PROVIDER=gcs_worm
AUDIT_ANCHOR_GCS_BUCKET=<preconfigured-worm-bucket>
AUDIT_ANCHOR_GCS_REGION=asia-south1
AUDIT_ANCHOR_GCS_PREFIX=aether-audit-anchors
AUDIT_ANCHOR_REQUIRE_LOCKED_RETENTION=true
AUDIT_ANCHOR_MIN_RETENTION_DAYS=2555
AUDIT_ANCHOR_BATCH_SIZE=25
AUDIT_ANCHOR_CADENCE_SECONDS=60
```
4. **Mandatory Dry-Run Validation BEFORE Turning On Writes:**
```powershell
.\.venv\Scripts\python.exe .\scripts\verify_audit_anchor.py --validate-config --gcs-bucket <bucket> --region asia-south1 --min-retention-days 2555
```

---

## 2. Independent Offline & External Verification CLI

Verify a citizen's downloaded `AuditExportJson` completely outside the web server and ORM:
```powershell
# Offline cryptographic verification (no GCP network needed):
.\.venv\Scripts\python.exe .\scripts\verify_audit_anchor.py --bundle .\aether-audit-export.json

# Full external GCS WORM verification (requires read-only GCS ADC):
.\.venv\Scripts\python.exe .\scripts\verify_audit_anchor.py --bundle .\aether-audit-export.json --fetch-external --min-retention-days 2555
```
Expected exit codes: `0` when cryptographic checks pass (and external passes if `--fetch-external` set); `1` on tampering, mismatch, or failed WORM check.

---

## 3. Signing Key Rotation Procedure

1. Generate a fresh Ed25519 keypair outside the database (`kid = rcpt-2027-02`).
2. Add the previous public key (`rcpt-2027-01`) to `AUDIT_ANCHOR_SIGNING_PUBLIC_KEYS_JSON` (`status: "RETIRED_VERIFY_ONLY"`) and mark its DB row `RETIRED_VERIFY_ONLY`.
3. Update `RECEIPT_KEY_ID`, `RECEIPT_ED25519_PRIVATE_KEY`, `RECEIPT_ED25519_PUBLIC_KEY` and restart `api` & `outbox-worker`.
4. Confirm both old and new checkpoints verify cleanly via `scripts/verify_audit_anchor.py` without invalidating historical exports.

---

## 4. Worker Health & Queue Monitoring

- Admin Console (`apps/admin-web`, role `DPO_VIEWER | AUDITOR | ADMIN`): inspects `External Audit Anchoring & WORM Checkpoints` backed by `GET /api/admin/audit/anchors`.
- Manual sealing (`POST /api/admin/audit/anchors/seal`) and DLQ retries (`POST /api/admin/audit/anchors/{delivery_id}/retry`) require `AUDITOR` or `ADMIN`.
- Citizen API (`GET /api/audit/anchor/health`, Screen 4 badges) stays responsive even during external storage outages.
