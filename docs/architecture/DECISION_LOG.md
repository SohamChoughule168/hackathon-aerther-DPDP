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
| **ADR-005** | Transactional Outbox + HMAC-SHA-256 Signed Webhooks + Replay/Idempotency Controls | Accepted | Backend, Simulator, Reliability |
| **ADR-006** | Deterministic, Explainable Privacy Health Score Formula | Accepted | Backend, Screen 1 UI |
| **ADR-007** | PostgreSQL 16 as Primary Database Target vs. SQLite Dev Mode | Accepted | DevOps, Backend, Testing |
| **ADR-008** | Separate Citizen (`citizen-web`) and Supporting Admin (`admin-web`) Applications | Accepted | Frontend, Admin, Security |
| **ADR-009** | Local Radix UI + Tailwind Primitives (Rejecting Blocked `shadcn` Skill) | Accepted | Frontend, Supply Chain Security |
| **ADR-010** | Backend-Only Gemini Multimodal Pipeline with Pre-AI PII Scrubbing & Draft Cards | Accepted | AI Scanner, Security, UX |
| **ADR-011** | Per-User SHA-256 Hash-Chained Audit Ledger, ReportLab PDF & Multi-Key Receipts | Accepted | Audit, Compliance, Screen 4 |
| **ADR-012** | Citizen/Admin Session Isolation, CSRF Defense & IDOR Prevention | Accepted | Auth, API Security |
| **ADR-013** | Preserving Append-Only Audit Trigger Against Demo Reset (`scripts/reset_demo_db.py`) | Accepted | Security, QA, Demo Ops |

---

## ADR-001: Preserve Five Blueprint Core Tables & Classify Additional Tables as Extensions

* **Context / Ambiguity:** Phase 1 workspace drafts (`docs/architecture/database-schema.md`) named tables `DataPrincipal`, `DataFiduciary`, `Consent`, `AuditEvent`, `ConsentReceipt`. However, the team blueprint (reproduced in Phase 2 requirements, noting the source PDF is not yet in the workspace) explicitly specifies five tables: `users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events` with exact starting columns. Additionally, production reliability (outbox webhook retries, signed receipts, AI scan drafts, admin RBAC) requires relational persistence beyond the 5 base tables.
* **Options Considered:**
  1. Replace blueprint table names with Phase 1 names (`DataPrincipal`, etc.).
  2. Cram webhook retry logs, receipt signatures, AI scan records, and admin users into JSON blobs inside the 5 tables.
  3. Preserve the exact 5 blueprint tables (`users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events`) with all blueprint columns intact + production columns, and add strictly justified **Phase 2 Extension Tables**.
* **Decision:** **Option 3.** The 5 blueprint tables are the canonical MVP core. Four Phase 2 Extension Tables are added (`consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`), plus an isolated simulator-owned table (`simulator_processing_records`) in a separate database schema (`simulator`) or separate database. Phase 1 docs remain preserved on disk for historical traceability, superseded by `ERD.md` and `DATA_DICTIONARY.md`.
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

## ADR-005: Transactional Outbox + HMAC-SHA-256 Signed Webhooks

* **Context:** If the backend commits a withdrawal in PostgreSQL and then attempts a synchronous HTTP call to the fiduciary simulator that fails or times out, database state and fiduciary state diverge, or retries create duplicate audit events.
* **Decision:**
  1. Inside a **single PostgreSQL ACID transaction**, `POST /api/consents/toggle` updates `user_consents`, appends an immutable `audit_events` record (with `webhook_status = PENDING`), and inserts a `webhook_deliveries` **outbox row** containing a unique `event_id` (nonce) and `idempotency_key`.
  2. An asynchronous dispatcher worker (in-process FastAPI background worker / async queue for prototype; separate worker process in Docker) signs the canonical payload: `X-Webhook-Signature: t=<unix_ts>,v1=<hmac_sha256_hex(secret, f"{t}.{raw_body}")>`, plus `X-Webhook-Id` (UUID nonce) and `Idempotency-Key`.
  3. Simulator verifies HMAC (constant-time `hmac.compare_digest`), checks `|now - t| <= 300s`, checks nonce cache (`X-Webhook-Id`), checks idempotency table, transitions its virtual processing record (`ACTIVE → PAUSED` on withdrawal, `PAUSED → DELETED` on deletion unless legal hold), and returns/dispatches a signed ACK receipt (`POST /api/webhooks/fiduciary-ack` or signed sync ACK envelope verified identically by Consent Manager).
  4. Retry policy: Exponential backoff + jitter (`2s, 8s, 30s, 120s, 300s`, max 5 attempts) → `FAILED_DLQ` with manual retry trigger in Admin Console.

---

## ADR-006: Deterministic, Explainable Privacy Health Score

* **Context:** The blueprint illustrates `72/100` as sample demo data. Hardcoding `72` violates engineering honesty and hides citizen control feedback when consents are withdrawn.
* **Decision:** Compute the score deterministically on the backend from live state (`0` to `100`, clamped):
  $$\text{Score} = \text{clamp}\left(100 - \sum P_{\text{optional}} - \sum P_{\text{risk}} - \sum P_{\text{pending\_ack}},\ 0,\ 100\right)$$
  * Base: `100`
  * Active Optional Consent Penalty: `-4` points per enabled optional purpose (`is_mandatory = false` AND `consent_status = GRANTED`)
  * Risk Flag Penalty (applied only when the risky purpose is `ACTIVE` or `WITHDRAWAL_REQUESTED`, NOT once `WITHDRAWN`/`STOPPED`): `-8` per `HIGH`/`CRITICAL` risk purpose, `-4` per `MEDIUM` risk purpose
  * Unresolved Withdrawal Friction Penalty: `-5` per consent stuck in `FAILED_DLQ` or `WITHDRAWAL_REQUESTED` past retry threshold
  * Legal Hold (`is_mandatory = true` or statutory hold): `0` penalty (cannot be blamed on citizen choice, though surfaced visually for transparency)
* **Verification on Seeded Demo State:** With 3 seeded optional marketing/analytics consents enabled (`3 × -4 = -12`) + 2 active risky optional purposes (`2 × -8 = -16`), `100 - 12 - 16 = 72/100`! When the citizen revokes Reliance's risky optional marketing consent (`-4 - 8 = -12` penalty removed), the score rises deterministically from **72 → 84/100**, creating an immediate, mathematically truthful demo moment!

---

## ADR-007: PostgreSQL 16 as Primary Target vs. SQLite Dev Mode

* **Context:** Team wants rapid hackathon iteration without brittle schema drift.
* **Evaluation:**
  * **PostgreSQL 16** supports native `UUID`, `JSONB`, `TIMESTAMPTZ`, `CHECK`/`ENUM` constraints, `SELECT ... FOR UPDATE SKIP LOCKED` (needed for atomic hash-chain sequencing and outbox workers), and strict `ON DELETE RESTRICT` enforcement.
  * **SQLite** lacks `SELECT ... FOR UPDATE`, coerces UUIDs/JSON/datetimes loosely, disables FK constraints unless `PRAGMA foreign_keys=ON` is executed per connection, and breaks concurrency under simultaneous FastAPI + background worker + Playwright E2E writes (`database is locked`).
* **Decision:** **PostgreSQL 16 via Docker Compose is mandatory for development, CI, and staging.** SQLite may only be used for isolated, in-memory domain logic unit tests (e.g., testing Privacy Health Score math or Pydantic validators), NEVER for migration verification, concurrency/outbox tests, or demo environments.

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

## ADR-010: Backend-Only Gemini Multimodal Pipeline & Non-Mutating Draft Cards

* **Context:** Privacy notices uploaded by citizens may contain personal data (if a citizen screenshots an active checkout/KYC page) and adversarial text (prompt injection inside malicious merchant pages).
* **Decision:**
  1. Browser uploads file (`PNG`, `JPG`, `WEBP`, `PDF`, max 5 MB) or pasted text (max 30,000 chars) directly to FastAPI `POST /api/notice/analyze`. Never expose `GEMINI_API_KEY` to Next.js.
  2. FastAPI validates magic bytes, streams multipart uploads via bounded `request.stream()` directly into RAM `io.BytesIO` (bypassing Starlette `UploadFile`'s 1 MB `/tmp` disk spooler), strips EXIF metadata, enforces `OCR_PII_MASKING_ENABLED=true` whenever binary screenshot/PDF uploads are enabled (rejecting binary uploads with `503 FEATURE_DISABLED_OCR_REQUIRED` if OCR masking is off), and runs two-pass regex PII redaction (covering Latin & Devanagari numerals) both pre-Gemini and post-Gemini before DB insert.
  3. Prompt isolates untrusted content inside `<untrusted_notice_document>` delimiters, enforces `response_schema` strict JSON via `google-genai` SDK (`gemini-2.5-flash` default pinned model, configurable via env), separates `evidence_quote` from `interpretation`, enforces confidence gating (`requires_human_review = true` if confidence < 0.70 or risk > 0.70), and returns a **Reviewable Draft Card** (`status = DRAFT_REVIEW_ONLY`) that **never modifies `user_consents`**.

---

## ADR-011: Per-User SHA-256 Hash-Chained Audit Ledger, ReportLab PDF & Multi-Key Receipts

* **Context:** Screen 4 provides downloadable JSON and PDF consent histories with receipt integrity verification. Global hash chains break per-user verification across concurrent citizens, and HTML-to-PDF renderers (WeasyPrint) risk SSRF/file disclosure (`/proc/self/environ`).
* **Decision:**
  * Partition `audit_events` hash chaining **per-user** (`(user_id, user_chain_seq)` locked via `SELECT id FROM users WHERE id = :uid FOR UPDATE`). Each row computes `event_hash = SHA256(canonical_json({id, user_id, user_chain_seq, prev_event_hash, fiduciary_id, user_consent_id, correlation_id, idempotency_key, action, before_state, after_state, webhook_status, created_at}))`. Rows are append-only (`REVOKE UPDATE, DELETE` + DB trigger).
  * Each consent transition issues a `consent_receipts` record signed with **Ed25519** (`RECEIPT_ED25519_PRIVATE_KEY` + `key_id`). `AuditExportJson` exports `receipt_public_keys: {key_id: public_key}` so historical receipts verify offline across key rotations, plus all canonical fields in `AuditTimelineItem`.
  * PDF generation uses **ReportLab** (programmatic drawing, zero HTML/CSS parsing, zero URL fetcher), eliminating XSS-in-PDF and SSRF risks, capped at 500 rows per sync export.
  * **Explicit Proof Boundary:** An exported receipt proves **(a)** the exact timestamped instruction issued via the Consent Manager, **(b)** the notice snapshot hash present at decision time, **(c)** that the user's log chain has not been altered since creation, and **(d)** whether a simulated fiduciary webhook ACK was cryptographically verified. It **does NOT prove** actual real-world database erasure at external Reliance, BEST, or Tata servers, nor does it constitute a DPBI-certified legal order.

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

* **Context:** `ERD.md` enforces `REVOKE UPDATE, DELETE` + `BEFORE UPDATE OR DELETE` trigger on `audit_events` for role `aether_app`, while QA and the 3-minute demo require resetting seeded state (`72/100`).
* **Decision:** Never weaken `aether_app` DB permissions or disable the immutability trigger in application code. Instead:
  1. Clean CI/E2E wipes run via a dedicated external owner-privilege script (`scripts/reset_demo_db.py`) in `local`/`test` environments outside `services/api` runtime credentials (`aether_app`).
  2. Runtime `POST /api/admin/demo/reset` (`ADMIN` role, strictly gated on `APP_ENV in ('local','test') and DEMO_MODE_ENABLED`) provisions a fresh deterministic demo profile/reset without granting `aether_app` `UPDATE`/`DELETE` rights on `audit_events`.
