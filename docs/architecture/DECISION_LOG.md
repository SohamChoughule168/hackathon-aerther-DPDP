# Architecture Decision Log (ADRs) — AETHER '27 Phase 2

**Project:** Citizen-First DPDP Consent Manager ("UPI for Personal Data")
**Owner:** `aether-architect` (Principal Solution Architect)
**Date:** 31 December 2026
**Status:** Accepted Phase 2 Architectural Baseline

---

## Summary Index

| ADR ID | Decision Title | Status | Impacts |
|---|---|---|---|
| **ADR-001** | Preserve 5 Blueprint Core Tables + Classify Phase 2 Extension Tables | Accepted | Database, Backend, Audit |
| **ADR-002** | Preserve 6 Blueprint API Endpoints + Supporting 4-Screen & Admin Namespaces | Accepted | API, Frontend, Admin, Simulator |
| **ADR-003** | Keyed HMAC-SHA-256 (`phone_hash`) + Random UUIDv4 (`users.id`) for Data-Blindness | Accepted | Security, Database, Auth |
| **ADR-004** | Multi-Dimensional Consent Lifecycle State Machine (5 Orthogonal Axes) | Accepted | Consent Engine, DB, UI, Simulator |
| **ADR-005** | Transactional Outbox + Separate Directional Webhook Keys (`kid`), Rotation & Compromise Handling | Accepted | Backend, Simulator, Security |
| **ADR-006** | Deterministic, Bounded, Illustrative Privacy Exposure Index (Non-Regulatory) | Accepted | Backend, Screen 1 UI |
| **ADR-007** | PostgreSQL 16 as Primary Database Target vs. SQLite Dev Mode | Accepted | DevOps, Backend, Testing |
| **ADR-008** | Separate Citizen (`citizen-web`) and Supporting Admin (`admin-web`) Applications | Accepted | Frontend, Admin, Security |
| **ADR-009** | Local Radix UI + Tailwind Primitives (Rejecting Blocked `shadcn` Skill) | Accepted | Frontend, Supply Chain Security |
| **ADR-010** | Backend-Only Gemini Multimodal Pipeline with Pre-AI PII Scrubbing & Draft Cards | Accepted | AI Scanner, Security, UX |
| **ADR-011** | Per-User SHA-256 Hash-Chained Audit Ledger, ReportLab PDF & Multi-Key Receipts | Accepted | Audit, Compliance, Screen 4 |
| **ADR-012** | Citizen/Admin Session Isolation, CSRF Defense & IDOR Prevention | Accepted | Auth, API Security |
| **ADR-013** | Preserving Append-Only Audit Trigger Against Demo Reset (`scripts/reset_demo_db.py`) | Accepted | Security, QA, Demo Ops |
| **ADR-014** | Orthogonal `processing_basis` (`CONSENT`/`LEGITIMATE_USE`), `service_criticality`, `retention_constraint` & Sec 7(a) `INDICATE_NON_CONSENT` | Accepted | DPDP Law, Schema, API, UI |
| **ADR-015** | Separate Inbound/Outbound Fiduciary Webhook Keys (`kid`), Rotation, Revocation & Compromise Runbook | Accepted | Security, Outbox, Simulator |
| **ADR-016** | Rule 4 Seven-Year Record Completeness (`DENIED`, Retrievable `consent_notices`, Sharing) & `audit_hash_roots` Anchoring | Accepted | Audit, Compliance, DB |

---

## ADR-001: Preserve Five Blueprint Core Tables & Classify Additional Tables as Extensions

* **Context / Ambiguity:** Phase 1 workspace drafts (`docs/architecture/database-schema.md`) named tables `DataPrincipal`, `DataFiduciary`, `Consent`, `AuditEvent`, `ConsentReceipt`. However, the team blueprint (reproduced in Phase 2 requirements, noting the source PDF is not yet in the workspace) explicitly specifies five tables: `users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events` with exact starting columns. Additionally, production reliability (outbox webhook retries, signed receipts, AI scan drafts, admin RBAC) requires relational persistence beyond the 5 base tables.
* **Options Considered:**
  1. Replace blueprint table names with Phase 1 names (`DataPrincipal`, etc.).
  2. Cram webhook retry logs, receipt signatures, AI scan records, and admin users into JSON blobs inside the 5 tables.
  3. Preserve the exact 5 blueprint tables (`users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events`) with all blueprint columns intact + production columns, and add strictly justified **Phase 2 Extension Tables**.
* **Decision:** **Option 3.** The 5 blueprint tables are the canonical MVP core. Seven Phase 2/2.1 Extension Tables are added (`consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`, `audit_hash_roots`, `webhook_key_states`, `consent_notices`), plus an isolated simulator-owned schema (`simulator`). Phase 1 docs remain preserved on disk for historical traceability, superseded by `ERD.md` and `DATA_DICTIONARY.md`.
* **Consequences:** 100% traceability to the team blueprint while supporting atomic transactional outbox delivery, receipt verification, non-mutating AI draft cards, and admin RBAC separation.

---

## ADR-002: Preserve Six Blueprint Endpoints + Versionable Supporting Routes

* **Context / Ambiguity:** Phase 1 `docs/architecture/api-contracts.md` listed `/api/v1/consent/...`, whereas the team blueprint explicitly mandates:
  * `GET /api/dashboard/{user_id}`
  * `GET /api/fiduciaries/{fid}/consents`
  * `POST /api/consents/toggle`
  * `POST /api/notice/analyze`
  * `GET /api/audit/export/{user_id}`
  * `POST /mock/{company}/webhook/consent`
* **Options Considered:**
  1. Prefix everything with `/api/v1/` and drop the exact blueprint paths.
  2. Keep exact blueprint paths as canonical routes and omit supporting endpoints (like auth, deletion requests, simulator ACK callbacks, receipt verification, admin console).
  3. Implement the exact 6 blueprint paths as canonical endpoints (`API_CONTRACTS.md`, `openapi.yaml`), add required supporting citizen, callback, simulator, and `/api/admin/...` endpoints under consistent REST conventions, and support future versionability via `X-API-Version: 2027-01` header negotiation and `/api/v2/...` path prefixing for breaking changes.
* **Decision:** **Option 3.** Exact blueprint endpoints remain intact so judges, blueprint docs, and frontend mocks match zero-translation; missing lifecycle flows (separate `POST /api/consents/delete-request`, `POST /api/webhooks/fiduciary-ack`, `GET /api/audit/receipts/{receipt_id}/verify`, `PATCH /api/users/{user_id}/preferences`) are cleanly added.

---

## ADR-003: Keyed HMAC-SHA-256 (`phone_hash`) + Random UUIDv4 Internal Identifier

* **Context:** The blueprint proposes salted SHA-256 hashing for `users.phone_hash`. Indian mobile numbers (`+91` + 10 digits, starting 6–9) span only $4 \times 10^9$ possible values ($\approx 32$ bits of entropy). Even with a per-user salt stored in the database, a DB dump allows offline brute-force reversal at billions of hashes/sec on modern GPUs.
* **Options Considered:**
  1. Unsalted SHA-256 (unacceptable — trivial rainbow table).
  2. Salted SHA-256 with DB-stored salt (vulnerable if DB leaked without external secret).
  3. **Keyed HMAC-SHA-256** (`HMAC-SHA256(PHONE_PEPPER_KEY, canonical_e164_phone)`) using an environment-managed 256-bit secret pepper key (`PHONE_PEPPER_KEY_V1`), stored in `users.phone_hash` alongside `phone_hash_key_version`, while using random **UUIDv4 (`users.id`)** everywhere internally, in URLs, in webhooks, and in audit exports.
* **Decision:** **Option 3.**
* **Residual Risk & Rotation Strategy:** Keyed HMAC is **pseudonymization, NOT anonymization**. If `PHONE_PEPPER_KEY` and the DB are both compromised, a brute-force search over $4 \times 10^9$ numbers succeeds. Mitigations: (a) strict E.164 normalization before HMAC + atomic cross-version row-lock upgrade (`V1 -> V2`) during login, (b) store `PHONE_PEPPER_KEY` in KMS/Secrets Manager/env vars separate from PostgreSQL backups, (c) never pass `phone_hash` to fiduciaries, Gemini, logs, or exported receipts — only `users.id` locally and `HMAC-SHA-256(PAIRWISE_SUBJECT_KEY, f"{fiduciary_slug}:{user_id}")` (`pairwise_subject_id`) across fiduciary boundaries (see [PRIVACY_DATA_MAP.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/security/PRIVACY_DATA_MAP.md)).

---

## ADR-004: Multi-Dimensional Consent Lifecycle State Machine

* **Context:** Consent cannot be modeled as a single boolean (`granted: true/false`) under DPDP Act Sections 6(4)–6(6) and 8(7). Withdrawal stops processing, does NOT equate to instant erasure, and must respect sectoral legal holds. Furthermore, the simulator operates an asynchronous state progression (`ACTIVE → PAUSED → DELETED`).
* **Decision:** Model **five distinct, orthogonal state dimensions**:
  1. `consent_status` (on `user_consents`): `NOT_GRANTED | GRANTED | WITHDRAWAL_REQUESTED | WITHDRAWN | EXPIRED`
  2. `processing_status` (on `user_consents`): `NOT_STARTED | ACTIVE | PAUSED | STOPPED`
  3. `deletion_status` (on `user_consents`): `NONE | ELIGIBLE | DELETION_REQUESTED | DELETION_ACKNOWLEDGED | SIMULATED_DELETED | BLOCKED_BY_LEGAL_HOLD`
  4. `retention_status` (on `user_consents` / `audit_events`): `NONE | STATUTORY_AUDIT_7YR | FIDUCIARY_LEGAL_HOLD | EXPIRED_PURGE_ELIGIBLE`
  5. `webhook_delivery_status` (on `audit_events` & `webhook_deliveries`): `NOT_APPLICABLE | PENDING | DISPATCHED | RETRYING | ACKNOWLEDGED | FAILED_DLQ`
* **UI Categorization Mapping:** Every `consent_purposes` / `user_consents` pair resolves deterministically to one or more of the blueprint's 4 UI badges:
  * `Active (Required)` — `is_mandatory = true` and `processing_status = ACTIVE`
  * `Optional` — `is_mandatory = false` (toggleable by citizen)
  * `Legal Hold` — `legal_hold_reason IS NOT NULL` / `retention_status = FIDUCIARY_LEGAL_HOLD`
  * `Risk Flag` — `risk_severity IN ('MEDIUM', 'HIGH', 'CRITICAL')` (e.g., third-party ad-tech sharing, excessive GPS, unacknowledged withdrawal > SLA, or AI-flagged dark pattern)
* **Consequences:** `POST /api/consents/toggle` handles **consent grant/withdrawal**; a separate `POST /api/consents/delete-request` initiates **erasure requests** and explicitly blocks deletion when `FIDUCIARY_LEGAL_HOLD` is active.

---

## ADR-005: Transactional Outbox + Separate Directional Webhook Keys (`kid`), Rotation & Compromise Handling

* **Context:** If the backend commits a withdrawal in PostgreSQL and then attempts a synchronous HTTP call to the fiduciary simulator that fails or times out, database state and fiduciary state diverge, or retries create duplicate audit events. Furthermore, sharing one symmetric webhook secret per fiduciary across both outbound requests and inbound ACK callbacks prevents independent direction-scoped key rotation or compromise isolation.
* **Decision:**
  1. Inside a **single PostgreSQL ACID transaction**, `POST /api/consents/toggle` updates `user_consents`, appends an immutable `audit_events` record (with `webhook_status = PENDING`), and inserts a `webhook_deliveries` **outbox row** containing a unique `event_id` (nonce) and `idempotency_key`.
  2. Each fiduciary (`reliance`, `best`, `tata`) uses **strictly separate outbound keys** (Consent Manager signs → Fiduciary verifies) and **inbound keys** (Fiduciary signs ACK callback → Consent Manager verifies), identified explicitly via `X-Webhook-Key-Id: <kid>` and embedded in `X-Webhook-Signature: t=<unix_ts>,kid=<kid>,v1=<hmac_sha256_hex(secret_for_kid, f"{t}.{raw_body}")>`. Key lifecycles (`ACTIVE | VERIFY_ONLY_GRACE | REVOKED`) are governed per **ADR-015**.
  3. Simulator verifies `kid` status (`ACTIVE`/`VERIFY_ONLY_GRACE`, rejecting `REVOKED` with `401 KEY_REVOKED`), HMAC (`hmac.compare_digest`), `|now - t| <= 300s`, `X-Webhook-Id` nonce cache, and idempotency key, transitions its virtual processing record (`ACTIVE → PAUSED` on withdrawal, `PAUSED → DELETED` on deletion unless legal hold), and signs its ACK with its **inbound** `ACTIVE` key.
  4. Retry policy: Exponential backoff + jitter (`2s, 8s, 30s, 120s, 300s`, max 5 attempts) → `FAILED_DLQ` with manual retry trigger in Admin Console.

---

## ADR-006: Deterministic, Bounded, Illustrative Privacy Exposure Index (Non-Regulatory)

* **Context:** The blueprint illustrates `72/100` as sample demo data. Using the term "Privacy Health Score" can mislead citizens into treating an internal heuristic as an official DPDP compliance rating, and higher exposure scores must unambiguously decrease when optional tracking is withdrawn.
* **Decision:** Rename the metric to **Illustrative Privacy Exposure Index** (`privacy_exposure_index`, bounded integer `[0, 100]`, `0 = lowest modeled exposure`, `100 = highest modeled exposure`, `is_regulatory_metric: false`), computed deterministically on the backend:
  $$\text{Privacy Exposure Index} = \text{clamp}\left(4 \cdot N_{\text{optional\_active}} + 8 \cdot N_{\text{high\_risk\_active}} + 4 \cdot N_{\text{med\_risk\_active}} + 5 \cdot N_{\text{dlq}},\ 0,\ 100\right)$$
  * Active Optional Consent (`processing_basis = 'CONSENT'` AND `consent_status = 'GRANTED'`): `+4` exposure points per purpose.
  * Active High/Critical Risk Flag (`processing_status IN ('ACTIVE', 'PAUSED')`): `+8` exposure points per purpose.
  * Active Medium Risk Flag (`processing_status IN ('ACTIVE', 'PAUSED')`): `+4` exposure points per purpose.
  * Unresolved Withdrawal Friction (`FAILED_DLQ` or stuck `WITHDRAWAL_REQUESTED` > 60s): `+5` exposure points per purpose.
  * Non-Consent / Non-Optional Grounds (`LEGITIMATE_USE`, `ESSENTIAL_FOR_SERVICE`, `STATUTORY_RETENTION_HOLD`): `0` discretionary exposure weight (surfaced visually for transparency, governed by Sec 7(a) cessation or statutory rules).
* **Seeded Calibration & Blueprint Mapping:** On the seeded demo baseline (`3` active optional consents `× 4 = 12`, `2` active high-risk optional `× 8 = 16`, `0` DLQ), the **Privacy Exposure Index = `28 / 100`** (which equals `100 - 72` against the blueprint's `72/100` inverse sample control figure). When the citizen withdraws Reliance Retail Loyalty (`-4 - 8 = -12`), the **Privacy Exposure Index drops deterministically from `28 → 16 / 100`**. Both UI and OpenAPI explicitly disclose that this index is illustrative and non-regulatory.

---

## ADR-007: PostgreSQL 16 as Primary Target vs. SQLite Dev Mode

* **Context:** Team wants rapid hackathon iteration without brittle schema drift.
* **Evaluation:**
  * **PostgreSQL 16** supports native `UUID`, `JSONB`, `TIMESTAMPTZ`, `CHECK`/`ENUM` constraints, `SELECT ... FOR UPDATE SKIP LOCKED` (needed for atomic hash-chain sequencing and outbox workers), and strict `ON DELETE RESTRICT` enforcement.
  * **SQLite** lacks `SELECT ... FOR UPDATE`, coerces UUIDs/JSON/datetimes loosely, disables FK constraints unless `PRAGMA foreign_keys=ON` is executed per connection, and breaks concurrency under simultaneous FastAPI + background worker + Playwright E2E writes (`database is locked`).
* **Decision:** **PostgreSQL 16 via Docker Compose is mandatory for development, CI, and staging.** SQLite may only be used for isolated, in-memory domain logic unit tests (e.g., testing Privacy Exposure Index math or Pydantic validators), NEVER for migration verification, concurrency/outbox tests, or demo environments.

---

## ADR-008: Separate Citizen App and Supporting Admin/Auditor Console

* **Context:** `separate-apps` rule mandates separate citizen and admin codebases; blueprint defines 4 citizen screens and mentions a DPO/Auditor persona.
* **Decision:**
  * **`apps/citizen-web/`** hosts ONLY the 4 blueprint citizen MVP screens (`/`, `/fiduciaries/[id]`, `/scanner`, `/history`).
  * **`apps/admin-web/`** is a physically separate Next.js application classified explicitly as **Supporting / Stretch Scope** (auditor telemetry, webhook DLQ inspection, signature/chain verifier, demo seed reset) protected by RBAC (`ADMIN`, `AUDITOR`, `DPO_VIEWER`). Zero shared UI code with `citizen-web`; shared DTO contracts reside only in `packages/shared-types/`. Neither app holds backend secrets.

---

## ADR-009: Local Radix UI + Tailwind Primitives Instead of Blocked `shadcn` Skill

* **Context:** Phase 1 security audit blocked the external `shadcn` skill due to a critical `gptMalware` Socket finding.
* **Decision:** Do NOT install or invoke the blocked `shadcn` skill package. In Phase 3, `apps/citizen-web` and `apps/admin-web` will install official pinned `@radix-ui/react-*` npm packages (verified via `npm audit`) and author clean, local Tailwind CSS UI components (`Button`, `Card`, `Badge`, `Dialog`, `Tabs`, `Select`) directly in `src/components/ui/` without executing third-party CLI skill scripts.

---

## ADR-010: Backend-Only Gemini Multimodal Pipeline (Fail-Closed Privacy & Non-Mutating Draft Cards)

* **Context:** Privacy notices uploaded by citizens may contain personal data and adversarial text. Allowing fallback transmission of unmasked images/text if OCR/scrubbing fails, or routing real personal uploads to a non-ZDR free-tier LLM endpoint, violates `data-minimization`.
* **Decision:**
  1. Browser uploads file (`PNG`, `JPG`, `WEBP`, `PDF`, max 5 MB) or pasted text (max 30,000 chars) directly to FastAPI `POST /api/notice/analyze`. Never expose `GEMINI_API_KEY` to Next.js.
  2. **Fail-Closed Privacy Gate:** FastAPI streams multipart uploads via bounded `request.stream()` directly into RAM `io.BytesIO`, strips EXIF metadata, and executes mandatory local regex + OCR PII masking. **If PII scrubbing or OCR masking fails, throws, or is unavailable (`OCR_PII_MASKING_ENABLED=false`), the endpoint MUST fail closed (`503 AI_PRIVACY_GUARD_UNAVAILABLE`) — NEVER forward unmasked original documents to Gemini.**
  3. **Fail-Closed Provider Privacy Gate:** When `GEMINI_TIER_MODE == "hackathon_synthetic_demo"` (where Google free-tier prompts may be logged/reviewed) OR `AI_DPA_VERIFIED != true`, external Gemini calls for user-uploaded documents/arbitrary text are **strictly blocked (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`)**. Only built-in static `sample_preset` synthetic fixtures (or pre-scrubbed synthetic test cases inside an explicit non-production `SYNTHETIC_DEMO_ONLY` sandbox flag) may execute externally; live user uploads require `paid_api`/`vertex_zdr` + `AI_DPA_VERIFIED=true`.
  4. Prompt isolates untrusted content inside `<untrusted_notice_document>` delimiters, enforces `response_schema` strict JSON via `google-genai` SDK (`gemini-2.5-flash`), re-runs `pii_scrubber` post-Gemini, separates `evidence_quote` from `interpretation`, applies confidence gating (`< 0.70` or risk `> 0.70`), and returns a **Reviewable Draft Card** (`DRAFT_REVIEW_ONLY`) that **never modifies `user_consents`**.

---

## ADR-011: Per-User SHA-256 Hash-Chained Audit Ledger, ReportLab PDF & Multi-Key Receipts

* **Context:** Screen 4 provides downloadable JSON and PDF consent histories with receipt integrity verification, and DPDP Rules First Schedule Part B Items 3 & 4 mandate 7-year retention of consents given/denied/withdrawn, notices, and sharing records.
* **Decision:**
  * Partition `audit_events` hash chaining **per-user** (`(user_id, user_chain_seq)` locked via `SELECT id FROM users WHERE id = :uid FOR UPDATE`). Every event captures `action` (`CONSENT_GRANTED`, `CONSENT_DENIED`, `WITHDRAWAL_*`, `SEC7A_NON_CONSENT_INDICATED`, `CESSATION_ACKNOWLEDGED`, `PROCESSING_STOPPED`, `DELETION_*`, `DATA_SHARING_RECORDED`), `notice_version_id` referencing an immutable append-only `consent_notices` row + `notice_snapshot_hash` + `notice_lang`, optional `transferee_fiduciary_id` + non-PII `sharing_metadata`, and computes `event_hash = SHA256(canonical_json(...))`.
  * Each consent decision/transition issues a `consent_receipts` record signed with **Ed25519** (`RECEIPT_ED25519_PRIVATE_KEY` + `key_id`). `AuditExportJson` exports `receipt_public_keys: {key_id: public_key}`, retrievable `notices` records (`consent_notices`), and `anchor_proof` (governed by **ADR-016**).
  * PDF generation uses **ReportLab** (programmatic drawing, zero HTML/CSS parsing, zero URL fetcher), capped at 500 rows per sync export.
  * **Explicit Proof Boundary:** Proves exact timestamped citizen instructions, full retrievable accompanying notice version (`consent_notices`), unbroken per-user hash chain anchored to `audit_hash_roots`, and simulated fiduciary ACK signatures; does **not** prove real-world enterprise database deletion, external third-party WORM immutability when running in local demo mode, or DPBI registration.

---

## ADR-012: Citizen/Admin Session Isolation, CSRF Defense & IDOR Prevention

* **Context:** Blueprint routes include `{user_id}` paths (`GET /api/dashboard/{user_id}`, `GET /api/audit/export/{user_id}`) and `receipt_id` verification (`GET /api/audit/receipts/{receipt_id}/verify`). Cross-subdomain deployments also expose `SameSite=Lax` cookies to sibling-origin CSRF.
* **Decision:**
  * Sign Citizen (`aud: "aether-citizen"`, `exp <= 2h`) and Admin (`aud: "aether-admin"`, `exp <= 30m`) JWTs with **distinct secrets** (`CITIZEN_JWT_SIGNING_SECRET` vs `ADMIN_JWT_SIGNING_SECRET`), pinned `HS256`, and Redis `jti` denylist on logout.
  * Set `HttpOnly`, `SameSite=Lax`, `Secure` + `__Host-` prefix on HTTPS, enforce strict `CORS_ALLOWED_ORIGINS`, and require `Origin`/`Referer` match + custom header `X-Aether-CSRF` on all state-changing cookie requests.
  * Enforce `current_user.id == path_user_id` on all `{user_id}` routes AND `receipt.user_id == current_user.id` on `/api/audit/receipts/{receipt_id}/verify` (`403 FORBIDDEN`).
  * Gate `POST /api/auth/demo-login` strictly behind `DEMO_MODE_ENABLED=true`.

---

## ADR-013: Preserving Append-Only Audit Trigger Against Demo Reset

* **Context:** `ERD.md` enforces `REVOKE UPDATE, DELETE` + `BEFORE UPDATE OR DELETE` trigger on `audit_events` for role `aether_app`, while QA and the 3-minute demo require resetting seeded state (`28/100` illustrative Privacy Exposure Index; inverse `72/100` blueprint sample).
* **Decision:** Never weaken `aether_app` DB permissions or disable the immutability trigger in application code. Instead:
  1. Clean CI/E2E wipes run via a dedicated external owner-privilege script (`scripts/reset_demo_db.py`) in `local`/`test` environments outside `services/api` runtime credentials (`aether_app`).
  2. Runtime `POST /api/admin/demo/reset` (`ADMIN` role, strictly gated on `APP_ENV in ('local','test') and DEMO_MODE_ENABLED`) provisions a fresh deterministic demo profile/reset without granting `aether_app` `UPDATE`/`DELETE` rights on `audit_events`.

---

## ADR-014: Orthogonal Legal Ground (`processing_basis`), `service_criticality`, `retention_constraint` & Section 7(a) Non-Consent

* **Context:** Under DPDP Act 2023 Section 4, personal data processing is lawful exclusively under **consent** (Section 6) or **certain legitimate uses** (Section 7). Conflating service-essentiality (`MANDATORY_SERVICE`) or statutory retention (`STATUTORY_RETENTION`) with an independent processing basis misrepresents statutory grounds, and blocking objection on all `LEGITIMATE_USE` rows violates DPDP Act **Section 7(a)** (where a citizen who voluntarily provided data can indicate non-consent at any time).
* **Decision:** Separate three orthogonal classifications across schema, API, UI, and simulators:
  1. **`processing_basis` (`CONSENT` | `LEGITIMATE_USE`)** + **`legitimate_use_subground`** (`NONE`, `SEC_7A_VOLUNTARY`, `SEC_7B_SUBSIDY`, `SEC_7D_STATE_DISCLOSURE`, `SEC_7E_LEGAL_DUTY`, `SEC_7I_EMPLOYMENT`).
  2. **`service_criticality` (`OPTIONAL` | `ESSENTIAL_FOR_SERVICE`)** synchronized with blueprint flag `is_mandatory` (`service_criticality == 'ESSENTIAL_FOR_SERVICE'`).
  3. **`retention_constraint` (`NONE_BEYOND_RULE4_AUDIT` | `STATUTORY_RETENTION_HOLD`)** paired with `legal_hold_reason`, `legal_hold_basis`, `legal_hold_expires_at`.
  4. **Distinct Actions:** `POST /api/consents/toggle` supports `GRANT` / `DENY` / `WITHDRAW` strictly for `processing_basis == 'CONSENT'` (DPDP Sec 6), AND supports **`INDICATE_NON_CONSENT`** (with normalized alias `REQUEST_CESSATION`) specifically for **`LEGITIMATE_USE` under `SEC_7A_VOLUNTARY`** (DPDP Sec 7(a)), triggering `NON_CONSENT_REQUESTED -> NON_CONSENT_INDICATED` + `PAUSED -> STOPPED` via signed webhook while surfacing any `ESSENTIAL_FOR_SERVICE` consequence notice. Non-discretionary Sec 7(b)–(j) statutory obligations reject both `WITHDRAW` and `INDICATE_NON_CONSENT` (`422 NON_DISCRETIONARY_STATUTORY_GROUND`).

---

## ADR-015: Directional Fiduciary Webhook Keys (`kid`), Rotation, Revocation & Compromise Handling

* **Context:** A single shared secret per fiduciary conflates outbound trust with inbound callback trust and lacks smooth rotation or compromise containment.
* **Decision:**
  * Maintain **separate keyrings** per fiduciary and direction (`OUTBOUND` vs `INBOUND`) in `webhook_key_states` (`kid`, `fiduciary_id`, `direction`, `status ∈ {'ACTIVE', 'VERIFY_ONLY_GRACE', 'REVOKED'}`).
  * Every webhook carries `X-Webhook-Key-Id: <kid>` and `X-Webhook-Signature: t=<unix>,kid=<kid>,v1=<hex>`. Senders sign exclusively with `ACTIVE` `kid`; receivers verify against `ACTIVE` or `VERIFY_ONLY_GRACE` `kid` for that exact `(fiduciary_slug, direction)` pair and reject `REVOKED` with `401 KEY_REVOKED`.
  * **Rotation:** Introduce new `kid_new` (`ACTIVE`), move `kid_old` to `VERIFY_ONLY_GRACE` for 24h, then transition `kid_old` to `REVOKED`.
  * **Emergency Compromise Runbook:** (1) Immediately revoke compromised `kid` (`status = REVOKED`, zero grace); (2) Pause affected fiduciary outbox dispatch (`DELIVERIES_PAUSED_KEY_COMPROMISE`) keeping citizen intents safe in `WITHDRAWAL_REQUESTED`; (3) Inject replacement out-of-band key (`ACTIVE`); (4) Re-sign queued outbox rows preserving original `Idempotency-Key` and verify recent events against `audit_hash_roots`.

---

## ADR-016: Independent Audit Hash-Root Anchoring & Seven-Year Retrievable Notice Records

* **Context:** An internal PostgreSQL hash chain alone cannot detect full-database history rewrites, and DPDP Rules First Schedule Part B Items 3(a)–(c) explicitly require maintaining 7-year records of consents given/denied/withdrawn, **actual notices preceding or accompanying consent requests** (a SHA-256 digest alone is insufficient), and transferee sharing records without persisting unnecessary raw PII.
* **Decision:**
  * Add **`consent_notices`** (append-only immutable table protected by `REVOKE UPDATE, DELETE` + trigger + 7-year `retention_until`) storing full non-PII localized notice versions (`notice_version`, `lang`, `full_notice_text`, `notice_payload_json`, `notice_sha256`). Every `user_consents` and `audit_events` row references `notice_version_id` (`ON DELETE RESTRICT`) alongside `notice_snapshot_hash`, retrievable via `GET /api/notices/{notice_version_id}` and bundled in `AuditExportJson.notices`.
  * Add **`audit_hash_roots`** storing periodic and on-export Ed25519-signed chain/Merkle root checkpoints (`user_id`, `max_user_chain_seq`, `merkle_or_chain_root`, `ed25519_anchor_signature`, `external_anchor_ref`). In simulated local mode without external WORM storage, roots are explicitly marked simulated local checkpoints (`external_anchor_ref: "local://simulated-checkpoint/..."`) so external immutability is never falsely claimed.
