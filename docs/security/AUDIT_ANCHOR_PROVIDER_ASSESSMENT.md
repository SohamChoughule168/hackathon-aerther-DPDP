# Audit Anchor Storage Provider Assessment — AETHER '27 (Phase 5B)

**Document Status:** Mandatory Pre-Implementation Infrastructure Gate (Phase 5B)
**Assessment Date:** 2027-01-02
**Prepared For:** AETHER '27 — Citizen-First DPDP Consent Manager (Hackathon Prototype)
**Assessed Purpose:** Independently controlled Write-Once-Read-Many (WORM) external anchoring for non-PII canonical Merkle audit checkpoints (`audit_hash_roots`).

> [!IMPORTANT]
> **Primary Recommendation:** **Google Cloud Storage (`GCS`) with Preconfigured Bucket Lock / Locked Object Retention** in a configurable Indian cloud region (default configurable `asia-south1` Mumbai, alternative `asia-south2` Delhi).
> **Current Operational State:** No cloud storage account or WORM bucket is currently provisioned for this hackathon workspace; therefore **external anchoring remains disabled (`AUDIT_ANCHOR_PROVIDER=local_simulated`)** by default. Automated CI runs mocked GCS adapter contract tests only, while live GCS integration tests remain strictly opt-in.

---

## 1. Existing Project Compatibility Check

Before evaluating external storage vendors, the codebase (`services/api/pyproject.toml`, `docs/ai/AI_PROVIDER_SUITABILITY_ASSESSMENT.md`, `.env.example`) was inspected:
- **Existing Cloud Ecosystem:** Phase 5A introduced Google Cloud SDK auth primitives (`google-auth`, `google-genai`) and standardized India data-residency planning around Google Cloud India regions (`asia-south1` Mumbai and `asia-south2` Delhi) so vertex/AI governance and compliance fall under a single Cloud Master Agreement (CMA) and Cloud Data Processing Addendum (CDPA).
- **AWS / Azure Status:** Zero AWS SDKs (`boto3`/`botocore`) or Azure Storage SDKs (`azure-storage-blob`) exist anywhere in the repository.

---

## 2. Primary Documentation Comparison (`2027-01-02`)

| Criterion | Google Cloud Storage (`Bucket Lock` & `Object Retention Lock`) | Amazon S3 (`Object Lock`) | Azure Blob Storage (`Immutable Storage`) |
|---|---|---|---|
| **Official Primary Sources** | [GCS Bucket Lock](https://cloud.google.com/storage/docs/bucket-lock), [Using Object Retention](https://cloud.google.com/storage/docs/object-lock), [GCS Locations](https://cloud.google.com/storage/docs/locations) | [S3 Object Lock Overview](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-overview.html), [Managing Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock-managing.html) | [Azure Immutable Storage Overview](https://learn.microsoft.com/en-us/azure/storage/blobs/immutable-storage-overview) |
| **India Data-Residency Regions** | `asia-south1` (Mumbai) and `asia-south2` (Delhi); single-region Standard/Coldline/Archive classes guarantee Indian storage residency. | `ap-south-1` (Mumbai) and `ap-south-2` (Hyderabad); strong regional availability. | `Central India` (Pune) and `South India` (Chennai) on GPv2 accounts. |
| **WORM Retention Mechanisms** | 1) **Bucket Retention Policy** (uniform minimum retention floor, permanently lockable via `lock_retention_policy(if_metageneration_match=...)`).<br>2) **Per-Object Retention Lock** (`Unlocked` Governance-equivalent vs irreversible `Locked` Compliance-equivalent) + `retain_until_time` + `temporaryHold` / `eventBasedHold`. | **Bucket must be created with Object Lock + Versioning enabled upfront**. Per-object modes: `GOVERNANCE` (bypassable via `s3:BypassGovernanceRetention`) or `COMPLIANCE` (irreversible, even AWS root cannot shorten/delete) + `LegalHold` (`ON`/`OFF`). | **Time-based retention policies** (unlocked -> permanently locked) at container or blob-version scope, plus legal holds. Not supported with Hierarchical Namespace (ADLS Gen2), NFS 3.0, or SFTP. |
| **Conditional Creation / Anti-Overwrite** | `if_generation_match=0` creates object **only if no live object exists** at key; returns `412 PreconditionFailed` on replay/equivocation. | `If-None-Match: *` header on `PutObject` returns `412 PreconditionFailed` if key exists. | Conditional `If-None-Match: *` on `PutBlob` + immutable blob version IDs. |
| **Version / Generation Metadata** | Server-assigned monotonic `generation`, `metageneration`, `crc32c`, `md5_hash`, server `retention_expiration_time`, `retention.mode`. | Immutable `VersionId`, `ETag`, `ObjectLockMode`, `ObjectLockRetainUntilDate`, `ObjectLockLegalHoldStatus`. | Immutable `VersionId`, `ETag`, container/version immutability state & expiry. |
| **Project IAM & Auth Fit** | Workload Identity / Application Default Credentials (`google-auth`, already present via Google stack); narrow split IAM: writer gets `storage.objects.create` + `storage.objects.get` + `storage.buckets.get` (never delete/admin); separate auditor gets read-only `storage.objects.get`. | Requires adding `boto3`/`botocore` + separate AWS IAM/STS trust federation alongside existing Google Cloud dependencies. | Requires `azure-storage-blob` + Azure Entra Workload ID; no existing Azure footprint in repo. |
| **Cost & Operational Complexity** | Low cost for small batched JSON manifests (~1–2 KB/checkpoint in Standard/Nearline); **single cloud vendor** shared with Vertex AI/Gemini governance. | Very low per-object cost, slightly more KMS/S3 versioning lifecycle overhead + second vendor governance/DPA. | Low cost, adds third cloud vendor stack unnecessarily for this codebase. |

---

## 3. Selection Decision & Configurable Region Rationale

1. **Selected Primary Adapter (`Phase 5B`):** **`GcsWormAnchorProvider`** backed by Google Cloud Storage (`google-cloud-storage`).
   - Why preferred: Reuses the repository's existing Google Cloud auth ecosystem (`google-auth` / ADC / Workload Identity), avoids adding multi-cloud credential sprawl (no justification for Azure or duplicate AWS billing/DPA pipelines alongside GCP), supports both immutable **Bucket Lock** (`bucket.retention_policy_locked`) and **Locked Object Retention** (`mode="Locked"`), provides native `if_generation_match=0` idempotent creation, and supports single-region Indian storage (`asia-south1` / `asia-south2`).
2. **Configurable Region Policy (Not Hardcoded):**
   - `AUDIT_ANCHOR_GCS_REGION` defaults to `"asia-south1"` (Mumbai, configurable via `.env` to `"asia-south2"` Delhi or another operator-approved region).
   - Mumbai (`asia-south1`) serves as the pragmatic default for an Indian DPDP Consent Manager prototype because Mumbai aligns with Vertex AI `asia-south1` availability and primary western-India transit/telecom demo hubs (`BEST`, `Reliance`, `Tata`), while Delhi (`asia-south2`) remains drop-in configurable for multi-region disaster recovery governance.
3. **Why Not Built-In Multi-Cloud:** Only one real cloud adapter (`GcsWormAnchorProvider`) is implemented per Phase 5B scope, behind the clean `AuditAnchorProvider` interface so an `S3ObjectLockAnchorProvider` could be plugged in later without altering Merkle trees, exports, UI, or the standalone verifier.

---

## 4. Irreversible Retention Consequences & Operator Safeguards

> [!CAUTION]
> **Permanent Financial & Operational Consequences of WORM Locks**
> Locking a GCS **Bucket Retention Policy** (`lock_retention_policy`) or writing a checkpoint with **`Object Retention Lock` mode `Locked` (2555 days / 7 years)** is **irreversible**—even Project Owners, Organization Admins, and Google Cloud Support cannot delete the objects, shorten the retention duration, or delete the bucket/project containing locked objects until `retention_expiration_time` passes (triggering ongoing storage billing for the full lock period).

Mandatory architectural guardrails enforced by code (`GcsWormAnchorProvider`):
1. **Zero Auto-Locking / Zero Bucket Mutation:** Application runtime code NEVER creates buckets, NEVER sets or increases bucket retention periods, NEVER invokes `bucket.lock_retention_policy()`, NEVER alters IAM, and NEVER sets irreversible `"Locked"` retention unless an existing bucket policy is already configured by infrastructure administrators (Terraform/CLI approval).
2. **Fail-Closed Verification Without Fallback:** When `AUDIT_ANCHOR_PROVIDER=gcs_worm` and `AUDIT_ANCHOR_REQUIRE_LOCKED_RETENTION=true` (production default), the adapter checks bucket and object metadata after upload and read-back; if retention is missing, unlocked, or shorter than configured minimum (`retention_expiration_time` check), it records **`ANCHOR_VERIFICATION_FAILED`** and raises an error—never silently downgrading to `SIMULATED_LOCAL`.
3. **Data-Blind Guarantee Under Irreversibility:** Precisely because external WORM objects cannot be erased prior to expiration (meaning any accidental PII upload would persist for years and violate erasure rights), `AuditAnchorManifest` payloads, object paths (`checkpoints/seq-...json`), and object metadata strictly prohibit user IDs, phone hashes, raw notices, and personal data.
4. **Dry-Run Config Validator:** Operators verify bucket existence, region match, retention lock state, and credential readiness before enabling external writes (`scripts/verify_audit_anchor.py --validate-config`).

---

## 5. Honest Prototype Status

- No live GCS bucket or GCP billing account is provisioned in this workspace.
- In default offline/local/CI runs (`AUDIT_ANCHOR_PROVIDER=local_simulated`), checkpoints operate in explicit **`SIMULATED_LOCAL`** mode (never mislabeled `EXTERNAL_WORM_VERIFIED`).
- `GcsWormAnchorProvider` is verified deterministically via mocked GCS client/blob contracts; live cloud WORM verification runs only when an operator executes opt-in integration tests against a pre-provisioned retention-locked GCS bucket.
