# Data Dictionary — AETHER '27 DPDP Consent Manager

**Owner:** `backend-engineer` & `aether-architect`
**Date:** 31 December 2026
**Compliance Rule:** `data-minimization` (Zero raw Aadhaar, PAN, bank account, raw phone, or GPS coordinates)

---

## Sensitivity Classification Legend

| Class | Meaning | Logging / Export Rule |
|---|---|---|
| `INTERNAL_ID` | Random UUIDv4 or sequence with zero embedded PII | Safe in APIs, URLs, logs, exports |
| `PSEUDONYM_KEYED` | Keyed HMAC-SHA-256 of normalized phone (NOT raw PII, NOT true anonymization) | **Never** expose to fiduciaries, Gemini, logs, or exports; auth lookup only |
| `NON_PII_CONFIG` | Public/seed fiduciary & localized purpose metadata | Safe across UI/API/exports |
| `LIFECYCLE_METADATA` | Consent statuses, timestamps, hashed notice snapshots | Safe in citizen exports & pseudonymous audit logs |
| `CRYPTO_PROOF` | SHA-256 hashes, Ed25519 signatures, TX refs | Safe & required in Screen 4 verification/exports |
| `SECRET_REF` | Name of env keyring var (e.g., `WEBHOOK_OUTBOUND_KEYS_RELIANCE`), NEVER raw secret value | Config metadata only |

---

## Part A: Five Blueprint Core Tables (Schema: `public`)

### 1. `users` (Blueprint Core Table 1)
*Blueprint fields preserved: `id`, `phone_hash`, `preferred_lang`, `created_at`.*

| Column | PostgreSQL Type | Nullable | Default / Constraint | Sensitivity | Description & Example |
|---|---|---|---|---|---|
| `id` | `UUID` | NO | `PK, gen_random_uuid()` | `INTERNAL_ID` | Pseudonymous citizen ID (`a1b2c3d4-...`) |
| `phone_hash` | `VARCHAR(64)` | NO | `UK (with key_version)` | `PSEUDONYM_KEYED` | Hex HMAC-SHA-256 of E.164 phone using `PHONE_PEPPER_KEY` (`9f86d081...`) |
| `phone_hash_key_version` | `SMALLINT` | NO | `1` | `NON_PII_CONFIG` | Key version supporting seamless pepper rotation (`1`) |
| `preferred_lang` | `VARCHAR(5)` | NO | `'en' CHECK IN ('en','hi','mr')` | `LIFECYCLE_METADATA` | Citizen UI & receipt language preference (`'hi'`) |
| `display_alias` | `VARCHAR(40)` | NO | `'Citizen User'` | `NON_PII_CONFIG` | Non-PII synthetic UI label (`'Aarav (Demo Citizen)'`) |
| `is_demo_user` | `BOOLEAN` | NO | `false` | `NON_PII_CONFIG` | Flags seeded hackathon demo account (`true`) |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | `LIFECYCLE_METADATA` | Account creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | NO | `now()` | `LIFECYCLE_METADATA` | Last preference update timestamp |

*Prohibited columns:* `phone_number`, `mobile`, `aadhaar`, `pan`, `email`, `bank_account`, `address`.

---

### 2. `fiduciaries` (Blueprint Core Table 2)
*Blueprint fields preserved: `id`, `name`, `category`, `webhook_url`, `dpdp_score`.*

| Column | PostgreSQL Type | Nullable | Default / Constraint | Sensitivity | Description & Example |
|---|---|---|---|---|---|
| `id` | `UUID` | NO | `PK` | `INTERNAL_ID` | Fiduciary UUID |
| `slug` | `VARCHAR(32)` | NO | `UK CHECK IN ('reliance','best','tata')` | `NON_PII_CONFIG` | Canonical URL/tenant key (`'reliance'`) |
| `name` | `VARCHAR(120)` | NO | — | `NON_PII_CONFIG` | Display name (`'Reliance — Jio / Retail (Simulator)'`) |
| `category` | `VARCHAR(80)` | NO | — | `NON_PII_CONFIG` | Sector category (`'Telecom & Retail'`) |
| `webhook_url` | `VARCHAR(255)` | NO | — | `NON_PII_CONFIG` | Allowlisted simulator callback endpoint (`'http://fiduciary-simulator:8001/mock/reliance/webhook/consent'`) |
| `outbound_signing_key_ref` | `VARCHAR(64)` | NO | — | `SECRET_REF` | Env keyring ref for Consent Manager → Fiduciary signatures (`'WEBHOOK_OUTBOUND_KEYS_RELIANCE'`) |
| `inbound_signing_key_ref` | `VARCHAR(64)` | NO | — | `SECRET_REF` | Env keyring ref for Fiduciary ACK → Consent Manager verification (`'WEBHOOK_INBOUND_KEYS_RELIANCE'`) |
| `active_outbound_kid` | `VARCHAR(48)` | NO | `FK -> webhook_key_states.kid` | `NON_PII_CONFIG` | Active outbound key identifier (`'rel-out-2027-01'`) |
| `active_inbound_kid` | `VARCHAR(48)` | NO | `FK -> webhook_key_states.kid` | `NON_PII_CONFIG` | Active inbound ACK key identifier (`'rel-in-2027-01'`) |
| `dpdp_score` | `INTEGER` | NO | `CHECK (0..100)` | `NON_PII_CONFIG` | Illustrative simulator baseline posture indicator (`68`, non-regulatory) |
| `is_simulator` | `BOOLEAN` | NO | `true CHECK (is_simulator = true)` | `NON_PII_CONFIG` | Prototype guard ensuring only simulated fiduciaries exist |
| `is_active` | `BOOLEAN` | NO | `true` | `NON_PII_CONFIG` | Integration enabled flag |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NO | `now()` | `NON_PII_CONFIG` | Record audit timestamps |

---

### 3. `consent_purposes` (Blueprint Core Table 3)
*Blueprint fields preserved: `id`, `fiduciary_id`, `data_type`, `purpose_code`, `is_mandatory`, `legal_hold_reason`.*

| Column | PostgreSQL Type | Nullable | Default / Constraint | Sensitivity | Description & Example |
|---|---|---|---|---|---|
| `id` | `UUID` | NO | `PK` | `INTERNAL_ID` | Purpose UUID |
| `fiduciary_id` | `UUID` | NO | `FK -> fiduciaries.id ON DELETE RESTRICT` | `INTERNAL_ID` | Owning fiduciary |
| `purpose_code` | `VARCHAR(64)` | NO | `UK (fiduciary_id, purpose_code)` | `NON_PII_CONFIG` | Machine code (`'RETAIL_PERSONALIZED_ADS'`) |
| `data_type` | `VARCHAR(120)` | NO | — | `NON_PII_CONFIG` | High-level data category (`'Purchase History & Device Ad ID'`) |
| `processing_basis` | `VARCHAR(32)` | NO | `'CONSENT' CHECK IN ('CONSENT','LEGITIMATE_USE')` | `NON_PII_CONFIG` | Actual DPDP Sec 4 legal ground (`CONSENT` Sec 6 vs `LEGITIMATE_USE` Sec 7 — never conflated with service criticality or retention) |
| `legitimate_use_subground` | `VARCHAR(32)` | NO | `'NONE' CHECK IN ('NONE','SEC_7A_VOLUNTARY','SEC_7B_SUBSIDY','SEC_7D_STATE_DISCLOSURE','SEC_7E_LEGAL_DUTY','SEC_7I_EMPLOYMENT')` | `NON_PII_CONFIG` | Distinguishes revocable Sec 7(a) voluntary provision (`INDICATE_NON_CONSENT`) from non-discretionary statutory duties |
| `service_criticality` | `VARCHAR(32)` | NO | `'OPTIONAL' CHECK IN ('OPTIONAL','ESSENTIAL_FOR_SERVICE')` | `NON_PII_CONFIG` | Service delivery classification (`ESSENTIAL_FOR_SERVICE` synced with `is_mandatory=true`) — NOT a legal processing ground |
| `retention_constraint` | `VARCHAR(32)` | NO | `'NONE_BEYOND_RULE4_AUDIT' CHECK IN ('NONE_BEYOND_RULE4_AUDIT','STATUTORY_RETENTION_HOLD')` | `NON_PII_CONFIG` | Post-collection retention obligation (`STATUTORY_RETENTION_HOLD` blocks auto-erasure under Sec 8(7)) — NOT a general processing basis |
| `localized_content` | `JSONB` | NO | — | `NON_PII_CONFIG` | Object keyed by `en`, `hi`, `mr` with `title`, `bullets[3]`, `withdrawal_consequence` |
| `is_mandatory` | `BOOLEAN` | NO | `false` | `NON_PII_CONFIG` | `true` for `Active (Required)` core service; `false` for `Optional` |
| `legal_hold_reason` | `VARCHAR(255)` | YES | — | `NON_PII_CONFIG` | Human explanation if statutory hold applies (`'TRAI & DoT Telecom Billing Retention'`) |
| `legal_hold_basis` | `VARCHAR(120)` | YES | — | `NON_PII_CONFIG` | Statutory citation (`'DPDP Sec 8(7) + DoT License Condition'`) |
| `legal_hold_duration_days` | `INTEGER` | YES | `CHECK (> 0)` | `NON_PII_CONFIG` | Explicit statutory period (e.g., `365`, `1825`) — never open-ended |
| `risk_severity` | `VARCHAR(16)` | NO | `'LOW' CHECK IN ('LOW','MEDIUM','HIGH','CRITICAL')` | `NON_PII_CONFIG` | Visual risk classification (`'HIGH'`) |
| `risk_reason_code` | `VARCHAR(64)` | YES | — | `NON_PII_CONFIG` | Code explaining risk badge (`'CROSS_ECOSYSTEM_PROFILING'`) |
| `is_active` | `BOOLEAN` | NO | `true` | `NON_PII_CONFIG` | Active purpose version flag |
| `version` | `INTEGER` | NO | `1` | `NON_PII_CONFIG` | Purpose schema version |
| `created_at` / `updated_at` | `TIMESTAMPTZ` | NO | `now()` | `NON_PII_CONFIG` | Record timestamps |

---

### 4. `user_consents` (Blueprint Core Table 4)
*Blueprint fields preserved: `id`, `user_id`, `purpose_id`, `status`, `notice_snapshot`, `updated_at`.*

| Column | PostgreSQL Type | Nullable | Default / Constraint | Sensitivity | Description & Example |
|---|---|---|---|---|---|
| `id` | `UUID` | NO | `PK` | `INTERNAL_ID` | Consent record UUID |
| `user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` | `INTERNAL_ID` | Pseudonymous citizen UUID |
| `purpose_id` | `UUID` | NO | `FK -> consent_purposes.id ON DELETE RESTRICT`, `UK(user_id, purpose_id)` | `INTERNAL_ID` | Linked purpose |
| `notice_version_id` | `UUID` | YES | `FK -> consent_notices.id ON DELETE RESTRICT` | `INTERNAL_ID` | Links to immutable 7-year versioned notice accompanying/preceding consent request |
| `processing_basis` | `VARCHAR(32)` | NO | `CHECK IN ('CONSENT','LEGITIMATE_USE')` | `LIFECYCLE_METADATA` | Snapshotted DPDP legal ground (`CONSENT` or `LEGITIMATE_USE`) |
| `legitimate_use_subground` | `VARCHAR(32)` | NO | `'NONE' CHECK IN ('NONE','SEC_7A_VOLUNTARY','SEC_7B_SUBSIDY','SEC_7D_STATE_DISCLOSURE','SEC_7E_LEGAL_DUTY','SEC_7I_EMPLOYMENT')` | `LIFECYCLE_METADATA` | Snapshotted Sec 7 subground governing `INDICATE_NON_CONSENT` eligibility |
| `service_criticality` | `VARCHAR(32)` | NO | `'OPTIONAL' CHECK IN ('OPTIONAL','ESSENTIAL_FOR_SERVICE')` | `LIFECYCLE_METADATA` | Snapshotted service-essentiality indicator |
| `retention_constraint` | `VARCHAR(32)` | NO | `'NONE_BEYOND_RULE4_AUDIT' CHECK IN ('NONE_BEYOND_RULE4_AUDIT','STATUTORY_RETENTION_HOLD')` | `LIFECYCLE_METADATA` | Snapshotted legal retention constraint |
| `status` | `VARCHAR(32)` | NO | `CHECK IN ('NOT_GRANTED','CONSENT_DENIED','GRANTED','WITHDRAWAL_REQUESTED','WITHDRAWN','NON_CONSENT_REQUESTED','NON_CONSENT_INDICATED','EXPIRED')` | `LIFECYCLE_METADATA` | Legal instruction state (`GRANTED`/`CONSENT_DENIED`/`WITHDRAWN` for Sec 6; `NON_CONSENT_*` for Sec 7(a)) |
| `processing_status` | `VARCHAR(24)` | NO | `CHECK IN ('NOT_STARTED','ACTIVE','PAUSED','STOPPED')` | `LIFECYCLE_METADATA` | Actual processing state (`'ACTIVE'`) |
| `deletion_status` | `VARCHAR(32)` | NO | `'NONE' CHECK IN ('NONE','ELIGIBLE','DELETION_REQUESTED','DELETION_ACKNOWLEDGED','SIMULATED_DELETED','BLOCKED_BY_LEGAL_HOLD')` | `LIFECYCLE_METADATA` | Separate erasure lifecycle state |
| `retention_status` | `VARCHAR(32)` | NO | `'STATUTORY_AUDIT_7YR' CHECK IN ('NONE','STATUTORY_AUDIT_7YR','FIDUCIARY_LEGAL_HOLD','EXPIRED_PURGE_ELIGIBLE')` | `LIFECYCLE_METADATA` | Legal retention state |
| `notice_snapshot` | `TEXT` | NO | — | `LIFECYCLE_METADATA` | Plain-text notice snapshot presented when consent was decided (zero PII) |
| `notice_snapshot_hash` | `VARCHAR(64)` | NO | — | `CRYPTO_PROOF` | SHA-256 of canonical `notice_snapshot` |
| `notice_lang` | `VARCHAR(5)` | NO | `'en' CHECK IN ('en','hi','mr')` | `LIFECYCLE_METADATA` | Language shown during decision |
| `legal_hold_expires_at` | `TIMESTAMPTZ` | YES | — | `LIFECYCLE_METADATA` | Explicit legal-hold release timestamp (required if `retention_status = 'FIDUCIARY_LEGAL_HOLD'`) |
| `retention_until` | `TIMESTAMPTZ` | NO | `created_at + 7 years` | `LIFECYCLE_METADATA` | Consent artefact retention expiry (DPDP Rules First Sch Part B Item 4(c)) |
| `version` | `INTEGER` | NO | `1` | `LIFECYCLE_METADATA` | Optimistic concurrency version counter |
| `granted_at` | `TIMESTAMPTZ` | YES | — | `LIFECYCLE_METADATA` | Last grant timestamp |
| `withdrawn_at` | `TIMESTAMPTZ` | YES | — | `LIFECYCLE_METADATA` | Last withdrawal timestamp |
| `updated_at` / `created_at` | `TIMESTAMPTZ` | NO | `now()` | `LIFECYCLE_METADATA` | Lifecycle timestamps |

---

### 5. `audit_events` (Blueprint Core Table 5 — Append-Only, Per-User Hash Chained)
*Blueprint fields preserved: `id`, `user_id`, `fiduciary_id`, `action`, `webhook_status`, `event_hash`, `created_at`.*

| Column | PostgreSQL Type | Nullable | Default / Constraint | Sensitivity | Description & Example |
|---|---|---|---|---|---|
| `id` | `UUID` | NO | `PK` | `INTERNAL_ID` | Audit event UUID |
| `user_chain_seq` | `BIGINT` | NO | `UK (user_id, user_chain_seq)` | `CRYPTO_PROOF` | Per-user monotonic sequence locking hash order (`42`) |
| `user_id` | `UUID` | NO | `FK -> users.id ON DELETE RESTRICT` | `INTERNAL_ID` | Pseudonymous citizen UUID |
| `fiduciary_id` | `UUID` | NO | `FK -> fiduciaries.id ON DELETE RESTRICT` | `INTERNAL_ID` | Target fiduciary UUID |
| `user_consent_id` | `UUID` | NO | `FK -> user_consents.id ON DELETE RESTRICT` | `INTERNAL_ID` | Target consent row |
| `transferee_fiduciary_id` | `UUID` | YES | `FK -> fiduciaries.id ON DELETE RESTRICT` | `INTERNAL_ID` | Transferee Data Fiduciary ID for Rule 4 Item 3(c) sharing logs |
| `notice_version_id` | `UUID` | YES | `FK -> consent_notices.id ON DELETE RESTRICT` | `INTERNAL_ID` | Immutable reference to full retrievable notice text (`consent_notices`) under Rule 4 Item 3(b) |
| `correlation_id` | `UUID` | NO | `INDEX` | `INTERNAL_ID` | End-to-end trace ID linking UI tap -> Outbox -> Simulator ACK |
| `idempotency_key` | `VARCHAR(128)` | NO | `UK` | `INTERNAL_ID` | Prevents duplicate transition writes |
| `action` | `VARCHAR(48)` | NO | `CHECK IN ('CONSENT_GRANTED','CONSENT_DENIED','WITHDRAWAL_REQUESTED','WITHDRAWAL_ACKNOWLEDGED','SEC7A_NON_CONSENT_INDICATED','CESSATION_ACKNOWLEDGED','PROCESSING_STOPPED','DELETION_REQUESTED','DELETION_ACKNOWLEDGED','DELETION_BLOCKED_BY_LEGAL_HOLD','DATA_SHARING_RECORDED','WEBHOOK_RETRY_FAILED','LEGAL_HOLD_RELEASED')` | `LIFECYCLE_METADATA` | Explicit domain action covering Rule 4 given/denied/withdrawn, Sec 7(a) cessation, & sharing records |
| `processing_basis` | `VARCHAR(32)` | NO | `CHECK IN ('CONSENT','LEGITIMATE_USE')` | `LIFECYCLE_METADATA` | DPDP legal ground active at event creation |
| `legitimate_use_subground` | `VARCHAR(32)` | NO | `'NONE' CHECK IN ('NONE','SEC_7A_VOLUNTARY','SEC_7B_SUBSIDY','SEC_7D_STATE_DISCLOSURE','SEC_7E_LEGAL_DUTY','SEC_7I_EMPLOYMENT')` | `LIFECYCLE_METADATA` | Sec 7 subground snapshot |
| `service_criticality` | `VARCHAR(32)` | NO | `'OPTIONAL' CHECK IN ('OPTIONAL','ESSENTIAL_FOR_SERVICE')` | `LIFECYCLE_METADATA` | Service criticality snapshot |
| `retention_constraint` | `VARCHAR(32)` | NO | `'NONE_BEYOND_RULE4_AUDIT' CHECK IN ('NONE_BEYOND_RULE4_AUDIT','STATUTORY_RETENTION_HOLD')` | `LIFECYCLE_METADATA` | Legal retention constraint snapshot |
| `reason_code` | `VARCHAR(32)` | YES | `CHECK IN ('NO_LONGER_NEEDED','PRIVACY_CONCERN','EXCESSIVE_PROFILING','PREFER_ALTERNATIVE','OTHER')` | `NON_PII_CONFIG` | Fixed non-PII withdrawal/denial reason enum (zero free-text PII trap) |
| `notice_snapshot_hash` | `VARCHAR(64)` | NO | — | `CRYPTO_PROOF` | SHA-256 of fiduciary notice preceding/accompanying this event (Rule 4 Item 3(b)) |
| `notice_lang` | `VARCHAR(5)` | NO | `'en' CHECK IN ('en','hi','mr')` | `LIFECYCLE_METADATA` | Language of notice presented at event time |
| `sharing_metadata` | `JSONB` | YES | — | `LIFECYCLE_METADATA` | Minimized non-PII sharing record `{source_slug, transferee_slug, data_categories, purpose_code}` |
| `before_state` | `JSONB` | NO | — | `LIFECYCLE_METADATA` | Snapshot `{consent_status, processing_status, deletion_status}` before event |
| `after_state` | `JSONB` | NO | — | `LIFECYCLE_METADATA` | Snapshot after event |
| `webhook_status` | `VARCHAR(24)` | NO | `CHECK IN ('NOT_APPLICABLE','PENDING','DISPATCHED','RETRYING','ACKNOWLEDGED','FAILED_DLQ')` | `LIFECYCLE_METADATA` | Webhook delivery state at event creation |
| `simulator_tx_ref` | `VARCHAR(64)` | YES | — | `CRYPTO_PROOF` | Fiduciary simulator transaction reference (`'SIM-REL-20270118-9F2A'`) |
| `prev_event_hash` | `VARCHAR(64)` | NO | `'0'*64` for user's `user_chain_seq = 1` | `CRYPTO_PROOF` | SHA-256 of user's preceding `audit_events` row |
| `event_hash` | `VARCHAR(64)` | NO | `UK` | `CRYPTO_PROOF` | SHA-256 over canonical JSON payload including `prev_event_hash` |
| `anchor_root_id` | `UUID` | YES | `FK -> audit_hash_roots.id ON DELETE RESTRICT` | `CRYPTO_PROOF` | Independent signed root checkpoint anchoring this event |
| `retention_until` | `TIMESTAMPTZ` | NO | `created_at + 7 years` | `LIFECYCLE_METADATA` | Statutory 7-year Consent Manager record retention |
| `created_at` | `TIMESTAMPTZ` | NO | `now()` | `LIFECYCLE_METADATA` | Immutable creation timestamp |

---

## Part B: Phase 2 Extension Tables (Justified Extensions)

### 6. `consent_receipts` (Signed Export & Verification Anchor)
* `id (UUID PK)`, `user_id (FK)`, `user_consent_id (FK)`, `audit_event_id (FK)`, `receipt_ref (VARCHAR UK, e.g. RCPT-2027-0001)`, `payload_hash (VARCHAR(64))`, `ed25519_signature (TEXT)`, `key_id (VARCHAR(32))`, `receipt_payload (JSONB, zero PII)`, `retention_until (TIMESTAMPTZ)`, `issued_at (TIMESTAMPTZ)`.

### 7. `webhook_deliveries` (Transactional Outbox & Retry Queue)
* `id (UUID PK)`, `audit_event_id (FK)`, `fiduciary_id (FK)`, `webhook_id (UUID UK — replay nonce)`, `idempotency_key (VARCHAR(128) UK)`, `event_type (VARCHAR(48))`, `payload (JSONB)`, `status (VARCHAR(24))`, `attempt_count (INTEGER)`, `max_attempts (INTEGER default 5)`, `last_http_status (INTEGER NULL)`, `last_error_code (VARCHAR(64) NULL — normalized error code only, zero stack traces)`, `simulator_tx_ref (VARCHAR(64) NULL)`, `next_attempt_at (TIMESTAMPTZ)`, `acknowledged_at (TIMESTAMPTZ NULL)`, `created_at`, `updated_at`.

### 8. `notice_analyses` (Advisory AI Scanner Draft Cards — No Raw Files/PII)
* `id (UUID PK)`, `user_id (FK)`, `input_type (VARCHAR(16) IN ('TEXT','IMAGE','PDF'))`, `source_lang (VARCHAR(5))`, `output_lang (VARCHAR(5))`, `input_sha256 (VARCHAR(64))`, `pii_redacted (BOOLEAN)`, `redacted_entity_count (INTEGER)`, `overall_risk_score (NUMERIC(4,3))`, `requires_human_review (BOOLEAN)`, `review_status (VARCHAR(24) DEFAULT 'DRAFT_REVIEW_ONLY')`, `findings_json (JSONB)`, `model_id (VARCHAR(64))`, `expires_at (TIMESTAMPTZ — e.g. +30 days)`, `created_at`.

### 9. `admin_operators` (Supporting Admin Console RBAC)
* `id (UUID PK)`, `username (VARCHAR(64) UK)`, `password_hash (VARCHAR(255) — Argon2id)`, `role (VARCHAR(24) CHECK IN ('DPO_VIEWER','AUDITOR','ADMIN'))`, `is_active (BOOLEAN)`, `last_login_at (TIMESTAMPTZ NULL)`, `created_at`.

### 10. `audit_hash_roots` (Independent Hash-Root Anchoring — ADR-016)
* `id (UUID PK)`, `anchor_scope (VARCHAR(16) CHECK IN ('PER_USER','GLOBAL_MERKLE'))`, `user_id (UUID NULL FK -> users.id ON DELETE RESTRICT)`, `max_user_chain_seq (BIGINT)`, `merkle_or_chain_root (VARCHAR(64) UK)`, `event_count (INTEGER)`, `ed25519_anchor_signature (TEXT)`, `key_id (VARCHAR(32))`, `external_anchor_ref (VARCHAR(128) NULL — WORM object-lock URI or transparency checkpoint ID)`, `retention_until (TIMESTAMPTZ)`, `anchored_at (TIMESTAMPTZ)`.

### 11. `webhook_key_states` (Directional Webhook Keys & Rotation — ADR-015)
* `kid (VARCHAR(48) PK, e.g. 'rel-out-2027-01')`, `fiduciary_id (UUID FK -> fiduciaries.id ON DELETE RESTRICT)`, `direction (VARCHAR(16) CHECK IN ('OUTBOUND','INBOUND'))`, `secret_env_ref (VARCHAR(64))`, `status (VARCHAR(24) CHECK IN ('ACTIVE','VERIFY_ONLY_GRACE','REVOKED'))`, `revocation_reason (VARCHAR(120) NULL)`, `activated_at (TIMESTAMPTZ)`, `rotated_at (TIMESTAMPTZ NULL)`, `revoked_at (TIMESTAMPTZ NULL)`.

### 12. `consent_notices` (Immutable Seven-Year Retrievable Versioned Notices — ADR-016)
* `id (UUID PK)`, `fiduciary_id (UUID FK -> fiduciaries.id ON DELETE RESTRICT)`, `purpose_id (UUID FK -> consent_purposes.id ON DELETE RESTRICT)`, `notice_version (VARCHAR(32), e.g. 'v2027.01')`, `lang (VARCHAR(5) CHECK IN ('en','hi','mr'))`, `title (TEXT)`, `full_notice_text (TEXT — non-PII complete fiduciary notice prose presented preceding/accompanying request)`, `notice_payload_json (JSONB — itemized data categories, declared purposes, DPO contact metadata, withdrawal/cessation instructions; zero raw PII)`, `notice_sha256 (VARCHAR(64) UK)`, `retention_until (TIMESTAMPTZ DEFAULT created_at + 7 years)`, `created_at (TIMESTAMPTZ)` — protected by append-only `REVOKE UPDATE, DELETE` + trigger alongside `audit_events`.
