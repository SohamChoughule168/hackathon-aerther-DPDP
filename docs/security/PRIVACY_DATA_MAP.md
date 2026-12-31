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
| **1** | **PostgreSQL (`public.*` & `simulator.*`)** | Random UUIDs, `phone_hash`, `processing_basis` (`CONSENT`/`LEGITIMATE_USE`), `legitimate_use_subground`, `service_criticality`, `retention_constraint`, immutable 7-yr **`consent_notices`**, `notice_snapshot_hash`, non-PII `sharing_metadata`, enums, per-user hash-chained audit JSON, `audit_hash_roots`, `webhook_key_states` (`kid` metadata only), `DRAFT_REVIEW_ONLY` AI findings | `phone_number`, `aadhaar`, `pan`, `bank_account`, `email`, raw `citizen_reason` text, raw file bytes, raw HMAC secrets | **F-01/Rule 4 Fixed:** Free-text `citizen_reason` replaced by strict enum `reason_code` so raw PII never enters 7-yr ledger; immutable **`consent_notices`** preserves full 7-yr accompanying notice text cleanly; Rule 4 logs `CONSENT_DENIED`, `SEC7A_NON_CONSENT_INDICATED`, & transferee refs. **F-03/ADR-016:** Anchored in `audit_hash_roots`. |
| **2** | **Application Logs (`structlog` / Uvicorn)** | `timestamp`, `level`, `correlation_id`, `user_id` (UUID), `analysis_id`, `fiduciary_slug`, HTTP status, `latency_ms` | Request bodies, `notice_text`, `Authorization` / `Cookie` headers, `phone_hash`, raw phone/Aadhaar/PAN, SQL bind values | Centralized `pii_log_filter` across both `services/api` and `services/fiduciary-simulator`; SQLAlchemy `echo=False` mandatory. |
| **3** | **API Error Responses (`ErrorEnvelope`)** | Standardized `error.code`, safe localized `error.message`, `correlation_id`, non-PII `details` (e.g., `purpose_code`) | FastAPI default `ValidationError` `"input"` echoes, Python stack traces, SQL errors, env secrets | **F-12 Fixed:** Global `RequestValidationError` and `Exception` handlers explicitly strip `input` fragments and raw tracebacks before serializing `ErrorEnvelope`. |
| **4** | **Client Analytics & Telemetry** | None (no third-party analytics SDK allowed) | Google Analytics, Mixpanel, Sentry capturing URL paths with `user_id` or DOM inputs | Prohibited by Next.js `Content-Security-Policy` (`connect-src` restricted strictly to `API_BASE_URL`). |
| **5** | **OpenTelemetry / Distributed Traces** | Span names, HTTP method/route template (`/api/dashboard/{user_id}`), `correlation_id`, duration | Raw path values if sensitive, `Cookie`/`Authorization`, query bodies, SQL parameters | **F-12 Fixed:** OTel instrumentation requires explicit span-attribute sanitizer dropping headers, cookies, request/response bodies, and DB bind args. |
| **6** | **Uploaded File Storage (Screen 3 Scanner)** | Zero persistent storage (`io.BytesIO` in RAM only, freed in `finally:` block) | Local `/tmp` disk files, Starlette `UploadFile` >1MB temp-file spooling, S3/Blob buckets | **F-05/F-07 Fixed:** Bounded `request.stream()` directly into `io.BytesIO` (never Starlette default 1MB `SpooledTemporaryFile`), strictly `<= 5 MB`. |
| **7** | **External AI Requests (Google Gemini)** | Curated synthetic `sample_preset` fixtures OR (when `paid_api`/`vertex_zdr` + `AI_DPA_VERIFIED=true`) stripped PNG pixels (no EXIF/GPS), fail-closed regex-scrubbed text, and OCR-blackout images | Unmasked Aadhaar, VID, PAN, phone (Latin & Devanagari `०-९`), IFSC, bank/card/UPI, email, EXIF GPS tags; arbitrary user files/text when DPA/OCR gate fails | **Phase 2.1 Fail-Closed Controls:** If `pii_scrubber`/OCR fails or `OCR_PII_MASKING_ENABLED=false`, request fails closed (`503 AI_PRIVACY_GUARD_UNAVAILABLE`). If `GEMINI_TIER_MODE=hackathon_synthetic_demo` or `AI_DPA_VERIFIED!=true`, user uploads/custom text fail closed (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`), permitting synthetic presets only. |
| **8** | **Webhook Payloads & Outbox Logs** | `event_type`, `correlation_id`, `fiduciary_slug`, `pairwise_subject_id`, `purpose_code`, `processing_basis`, `notice_snapshot_hash`, `consent_id`, `key_id` (`kid`), `simulator_tx_ref` | Raw phone, `phone_hash`, `users.id` (use `pairwise_subject_id`), raw stack dumps in `last_error_code`, raw HMAC secrets | **F-12/ADR-015 Fixed:** `webhook_deliveries.last_error_code` clamped to normalized `VARCHAR(64)`; distinct outbound vs inbound keys identified via `X-Webhook-Key-Id` (`kid`). |
| **9** | **Immutable Audit & Notice Records (`audit_events`, `consent_notices`, `consent_receipts`, `audit_hash_roots`)** | Per-user `user_chain_seq`, `action`, `processing_basis`, `notice_version_id` (`consent_notices` full non-PII notice), `notice_snapshot_hash`, non-PII `sharing_metadata`, `before_state`/`after_state`, `event_hash`, Ed25519 signature, signed `audit_hash_roots` checkpoint | Any raw PII or mutable cross-user pointers | **F-03/ADR-016 Fixed:** Per-user hash chain (`(user_id, user_chain_seq)`) + immutable `consent_notices` anchored to `audit_hash_roots` (labeled simulated in local demo mode). |
| **10** | **Citizen JSON / PDF Exports** | Timeline events, full retrievable `notices` map, `anchor_proof` (`audit_hash_roots`), `receipt_public_keys` map by `key_id`, `what_this_proves` / `what_this_does_not_prove` scope notice | HTML/CSS template injection, `file://` SSRF, `phone_hash`, other users' events | **F-02/ADR-016 Fixed:** Programmatic **ReportLab** PDF eliminates SSRF; JSON includes full `notices` records + signed `anchor_proof` + `sharing_metadata`. |

---

## 4. Data Retention & Purge Schedule (Separation of Concerns)

| Record / Store | Legal / Technical Basis | Retention Duration | Deletion / Purge Mechanism |
|---|---|---|---|
| **`audit_events`, `consent_notices`, `consent_receipts` & `audit_hash_roots`** | DPDP Rules 2025, First Schedule, Part B, Items 3 & 4(c) | **7 years (`retention_until = created_at + 7 years`)** | Append-only (`REVOKE UPDATE, DELETE` + trigger on `aether_app`); independent `audit_hash_roots` checkpoints mirrored to local/external anchor store; purged only after 7-year statutory expiry via privileged compliance job. |
| **`webhook_key_states`** | Operational key lifecycle metadata (`ADR-015`) | Grace window (`7 days`) / Revocation trace | Key metadata (`kid`, status, timestamps — zero secrets) retained for historical signature attribution; compromised key deleted from runtime env keyring immediately (`REVOKED` -> `401 KEY_REVOKED`). |
| **`user_consents` (Active / Withdrawn)** | Consent Manager lifecycle + Rule 4 record continuity | Active until withdrawn; artefact metadata retained 7 years | Withdrawal stops processing (`WITHDRAWN` / `STOPPED`); deletion is separate (`POST /api/consents/delete-request`). |
| **Fiduciary Legal-Hold Purposes** | DPDP Act Sec 8(7) Proviso + sectoral laws | Explicit `legal_hold_expires_at` (e.g., 1–5 yrs per sector) | `POST /api/consents/delete-request` returns `422 LEGAL_HOLD_ACTIVE` + logs `DELETION_BLOCKED_BY_LEGAL_HOLD`. |
| **`notice_analyses` (AI Draft Cards)** | Data minimization (advisory screening drafts only) | **30 days (`expires_at = created_at + 30 days`)** | Scheduled daily purge job deletes rows where `expires_at < now()`. |
| **Uploaded Scanner Files** | Zero-persistence privacy design | **0 seconds post-request** | RAM-only `BytesIO` closed and cleared in `finally:`. |
| **Replay Nonces (`simulator_nonces` & Redis ACK nonces)** | Replay window (`±300s`, cache TTL `600s`) | **10 minutes (`600 seconds`)** | Redis native TTL expiry; periodic cleanup job purges expired `simulator.simulator_nonces`. |
