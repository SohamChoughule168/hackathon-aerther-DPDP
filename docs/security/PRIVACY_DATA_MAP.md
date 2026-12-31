# Privacy Data Map & Data-Blind Architecture — AETHER '27

**Owner:** `aether-architect` & `privacy-security-reviewer` (Findings Integrated)
**Date:** 31 December 2026
**Status:** Phase 2 Reconciled Privacy Data Map
**Rules Enforced:** `data-minimization`, `no-secrets-frontend`, `retention-separation`, `no-fake-claims`

---

## 1. Data-Blind Design Mandate

Under **DPDP Rules, 2025 — First Schedule, Part B, Item 2**, a Consent Manager *"shall ensure that the manner of making available the personal data or its sharing is such that the contents thereof are not readable by it."* AETHER '27 implements strict **data blindness** across all layers:

* **Allowed:** Pseudonymous UUIDv4 user IDs, keyed HMAC phone identifiers for login lookup only, non-PII fiduciary & purpose metadata, notice snapshots, consent/processing/deletion/retention state transitions, cryptographic hashes/signatures, and sanitized AI screening metadata.
* **Strictly Prohibited Everywhere:** Raw mobile phone numbers, Aadhaar numbers, Virtual IDs (VID), PAN numbers, bank account numbers, IFSC codes, payment card numbers, UPI IDs, raw GPS/location history, or raw uploaded files persisted to disk/DB.

---

## 2. End-to-End Identifier & Keyed Hash Strategy (ADR-003)

| Identifier | Construction | Where Stored | Who Sees It | Residual Re-Identification Risk & Controls |
|---|---|---|---|---|
| **Internal Citizen ID (`users.id`)** | Cryptographic random `UUIDv4` | PostgreSQL `public.*`, Citizen JWT `sub`, Audit Exports | Citizen app, Core API, Supporting Admin Console | **Pseudonymous only.** Zero identity bytes embedded; cannot reverse to phone/name without auth table. |
| **Login Lookup Key (`users.phone_hash`)** | `HMAC-SHA-256(PHONE_PEPPER_KEY_V{n}, normalize_e164(phone))` | PostgreSQL `users.phone_hash` + `phone_hash_key_version` | **Auth service lookup ONLY** — never returned in API JSON, exports, logs, or webhooks | **CRITICAL WARNING:** Indian mobile numbers (`+91` + `[6-9]\d{9}`) contain only $4 \times 10^9$ (~31.9 bits) possibilities. **Keyed HMAC is pseudonymization, NOT anonymization.** If DB + `PHONE_PEPPER_KEY` leak together, brute-force reversal takes seconds. Mitigations: (1) strict E.164 normalization before HMAC, (2) separate backup encryption & KMS/env isolation of `PHONE_PEPPER_KEY`, (3) zero exposure outside `auth`, (4) atomic cross-version key rotation (`V1 -> V2` under row lock). |
| **Pairwise Fiduciary Subject (`pairwise_subject_id`)** | `HMAC-SHA-256(PAIRWISE_SUBJECT_KEY, f"{fiduciary_slug}:{user_id}")` | Outbound Webhook Payload, `simulator.simulator_processing_records` | Core API Outbox & target Fiduciary Simulator only | Prevents cross-fiduciary citizen tracking across Reliance, BEST, and Tata simulators; `users.id` is never exposed to simulators. |

---

## 3. Ten-Sink PII Exposure & Boundary Matrix (Reconciled with Audit Findings)

| # | System Sink | Allowed Content | Explicitly Prohibited Content | Active Phase 2 Controls & Audit Remediation |
|---|---|---|---|---|
| **1** | **PostgreSQL (`public.*` & `simulator.*`)** | Random UUIDs, `phone_hash`, enums, localized purpose text, per-user hash-chained audit JSON, `DRAFT_REVIEW_ONLY` AI findings | `phone_number`, `aadhaar`, `pan`, `bank_account`, `email`, raw `citizen_reason` text, raw file bytes | **F-01 Fixed:** Free-text `citizen_reason` replaced by strict enum `reason_code` so raw PII can never lock into 7-year immutable `audit_events`. **F-03 Fixed:** `audit_events` partitioned per-user `(user_id, user_chain_seq)`. |
| **2** | **Application Logs (`structlog` / Uvicorn)** | `timestamp`, `level`, `correlation_id`, `user_id` (UUID), `analysis_id`, `fiduciary_slug`, HTTP status, `latency_ms` | Request bodies, `notice_text`, `Authorization` / `Cookie` headers, `phone_hash`, raw phone/Aadhaar/PAN, SQL bind values | Centralized `pii_log_filter` across both `services/api` and `services/fiduciary-simulator`; SQLAlchemy `echo=False` mandatory. |
| **3** | **API Error Responses (`ErrorEnvelope`)** | Standardized `error.code`, safe localized `error.message`, `correlation_id`, non-PII `details` (e.g., `purpose_code`) | FastAPI default `ValidationError` `"input"` echoes, Python stack traces, SQL errors, env secrets | **F-12 Fixed:** Global `RequestValidationError` and `Exception` handlers explicitly strip `input` fragments and raw tracebacks before serializing `ErrorEnvelope`. |
| **4** | **Client Analytics & Telemetry** | None (no third-party analytics SDK allowed) | Google Analytics, Mixpanel, Sentry capturing URL paths with `user_id` or DOM inputs | Prohibited by Next.js `Content-Security-Policy` (`connect-src` restricted strictly to `API_BASE_URL`). |
| **5** | **OpenTelemetry / Distributed Traces** | Span names, HTTP method/route template (`/api/dashboard/{user_id}`), `correlation_id`, duration | Raw path values if sensitive, `Cookie`/`Authorization`, query bodies, SQL parameters | **F-12 Fixed:** OTel instrumentation requires explicit span-attribute sanitizer dropping headers, cookies, request/response bodies, and DB bind args. |
| **6** | **Uploaded File Storage (Screen 3 Scanner)** | Zero persistent storage (`io.BytesIO` in RAM only, freed in `finally:` block) | Local `/tmp` disk files, Starlette `UploadFile` >1MB temp-file spooling, S3/Blob buckets | **F-05/F-07 Fixed:** Bounded `request.stream()` directly into `io.BytesIO` (never Starlette default 1MB `SpooledTemporaryFile`), strictly `<= 5 MB`. |
| **7** | **External AI Requests (Google Gemini)** | Stripped PNG pixels (no EXIF/GPS), regex-scrubbed text (`[REDACTED_PAN]`, `[REDACTED_PHONE]`, etc.), OCR-blackout images | Unmasked Aadhaar, VID, PAN, phone (Latin & Devanagari numerals `०-९`), IFSC, bank/card/UPI, email, EXIF GPS tags | **F-06/F-07 Fixed:** Binary screenshot/PDF uploads require `OCR_PII_MASKING_ENABLED=true` (if disabled in minimal dev, binary uploads return `503` and only text/presets run). `GEMINI_TIER_MODE` governs free-tier synthetic-only warning vs paid/Vertex ZDR. |
| **8** | **Webhook Payloads & Outbox Logs** | `event_type`, `correlation_id`, `fiduciary_slug`, `pairwise_subject_id`, `purpose_code`, `consent_id`, `simulator_tx_ref` | Raw phone, `phone_hash`, `users.id` (use `pairwise_subject_id`), raw stack dumps in `last_error_code` | **F-12 Fixed:** `webhook_deliveries.last_error_code` clamped to normalized `VARCHAR(64)` error codes; outbound payload validated by Pydantic. |
| **9** | **Immutable Audit Records (`audit_events` & `consent_receipts`)** | Per-user `user_chain_seq`, `action`, enum `reason_code`, `before_state`, `after_state`, `event_hash`, Ed25519 `signature` | Any raw PII or mutable cross-user pointers | **F-03 Fixed:** Per-user hash chain (`(user_id, user_chain_seq)`) prevents cross-tenant hash leaks and enables deterministic verification. |
| **10** | **Citizen JSON / PDF Exports** | Timeline events, `receipt_public_keys` map by `key_id`, `what_this_proves` / `what_this_does_not_prove` scope notice | HTML/CSS template injection, `file://` SSRF, `phone_hash`, other users' events | **F-02 Fixed:** PDF export uses programmatic **ReportLab** (zero HTML/CSS parsing, zero URL fetcher), eliminating WeasyPrint `/proc/self/environ` file-read and SSRF vectors. |

---

## 4. Data Retention & Purge Schedule (Separation of Concerns)

| Record / Store | Legal / Technical Basis | Retention Duration | Deletion / Purge Mechanism |
|---|---|---|---|
| **`audit_events` & `consent_receipts`** | DPDP Rules 2025, First Schedule, Part B, Items 3 & 4(c) | **7 years (`retention_until = created_at + 7 years`)** | Append-only (`REVOKE UPDATE, DELETE` + trigger on `aether_app`); archived/purged only after 7-year statutory expiry via privileged compliance job. |
| **`user_consents` (Active / Withdrawn)** | Consent Manager lifecycle + Rule 4 record continuity | Active until withdrawn; artefact metadata retained 7 years | Withdrawal stops processing (`WITHDRAWN` / `STOPPED`); deletion is separate (`POST /api/consents/delete-request`). |
| **Fiduciary Legal-Hold Purposes** | DPDP Act Sec 8(7) Proviso + sectoral laws | Explicit `legal_hold_expires_at` (e.g., 1–5 yrs per sector) | `POST /api/consents/delete-request` returns `422 LEGAL_HOLD_ACTIVE` + logs `DELETION_BLOCKED_BY_LEGAL_HOLD`. |
| **`notice_analyses` (AI Draft Cards)** | Data minimization (advisory screening drafts only) | **30 days (`expires_at = created_at + 30 days`)** | Scheduled daily purge job deletes rows where `expires_at < now()`. |
| **Uploaded Scanner Files** | Zero-persistence privacy design | **0 seconds post-request** | RAM-only `BytesIO` closed and cleared in `finally:`. |
| **Replay Nonces (`simulator_nonces` & Redis ACK nonces)** | Replay window (`±300s`, cache TTL `600s`) | **10 minutes (`600 seconds`)** | Redis native TTL expiry; periodic cleanup job purges expired `simulator.simulator_nonces`. |
