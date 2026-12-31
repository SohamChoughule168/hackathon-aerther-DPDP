# Security Controls & Phase 3 Acceptance Checklist — AETHER '27

**Owner:** `privacy-security-reviewer` (Audit Baseline) & `aether-architect`
**Date:** 31 December 2026
**Status:** Phase 2 Reconciled Security Controls Specification

---

## 1. Mandatory Control Specifications (Closing Audit Findings `F-01`–`F-12`)

### 1.1 Authentication, CSRF, CORS & Browser Hardening (`F-04`, `F-05`)
1. **Separate JWT Signing Domains:**
   - Citizen sessions signed with `CITIZEN_JWT_SIGNING_SECRET` (`HS256`, `iss="aether-api"`, `aud="aether-citizen"`, `exp <= 2h`, unique `jti` UUIDv4).
   - Admin sessions signed with `ADMIN_JWT_SIGNING_SECRET` (`HS256`, `iss="aether-api"`, `aud="aether-admin"`, `exp <= 30m`, unique `jti` UUIDv4).
   - `POST /api/auth/logout` and `/api/admin/auth/logout` record `jti` in Redis denylist until `exp`.
2. **Cookie Attributes & CSRF Defense:**
   - Cookies set with `HttpOnly=True`, `SameSite="lax"`, `Path="/"`, plus `Secure=True` and `__Host-` cookie name prefix in HTTPS environments.
   - **CSRF Protection:** All state-changing endpoints (`POST`, `PATCH`, `DELETE`) accepting cookie auth enforce **both** (a) strict `Origin` / `Referer` header match against `CORS_ALLOWED_ORIGINS` and (b) required custom header `X-Aether-CSRF: 1` (or double-submit CSRF token issued by `/api/auth/me` & `/api/auth/demo-login`), blocking simple cross-origin `<form>` posts from sibling subdomains.
3. **CORS & Security Headers:**
   - FastAPI `CORSMiddleware`: explicit `allow_origins=CORS_ALLOWED_ORIGINS` (never `*`), `allow_credentials=True`, explicit `allow_methods=["GET","POST","PATCH","OPTIONS"]`, explicit `allow_headers=["Content-Type","Authorization","Idempotency-Key","X-Aether-CSRF","X-API-Version"]`.
   - Next.js `next.config` response headers: `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' <API_BASE_URL>; frame-ancestors 'none'; object-src 'none'; base-uri 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`.
4. **Demo Environment Gate:**
   - `POST /api/auth/demo-login` and `POST /api/admin/demo/reset` strictly verify `settings.DEMO_MODE_ENABLED is True` and `settings.APP_ENV in ("local", "test", "hackathon_demo")`, returning `404`/`403` otherwise.

### 1.2 Authorization, IDOR & Tenant Isolation (`F-08`)
1. Every `{user_id}` endpoint (`/api/dashboard/{user_id}`, `/api/users/{user_id}/preferences`, `/api/audit/history/{user_id}`, `/api/audit/export/{user_id}`, `/api/audit/verify-chain/{user_id}`, `/api/notice/analyses/{user_id}`) asserts `current_user.id == path_user_id` (`403 FORBIDDEN`).
2. `GET /api/audit/receipts/{receipt_id}/verify` asserts `receipt.user_id == current_user.id` (`403 FORBIDDEN`).
3. `POST /api/webhooks/fiduciary-ack` inspects `X-Webhook-Key-Id` (`kid`), verifies the key belongs strictly to `payload.fiduciary_slug` AND `direction == 'INBOUND'` (never accepting outbound keys or `REVOKED` `kid`s -> `401 KEY_REVOKED`) in `WEBHOOK_INBOUND_KEYS_*`, verifies HMAC signature + `±300s` timestamp + Redis `X-Webhook-Id` nonce (`TTL 600s`) + `Idempotency-Key`, and asserts `consent.purpose.fiduciary.slug == payload.fiduciary_slug` (`403 TENANT_MISMATCH`).
4. `apps/admin-web` RBAC (`DPO_VIEWER`, `AUDITOR`, `ADMIN`) enforces role scopes on every `/api/admin/*` route (with key rotation `/api/admin/webhooks/keys/rotate` and emergency compromise revocation `/revoke` restricted strictly to `ADMIN`) and provides zero endpoints capable of modifying `user_consents`.

### 1.3 Audit Ledger Integrity, Hash-Root Anchoring & Non-Weakened `demo/reset` (`F-02`, `F-03`, `F-06`, `ADR-016`)
1. **Per-User Hash Chain & Rule 4 Record Completeness:** `audit_events` locks the owning `users` row (`SELECT id FROM users WHERE id = :uid FOR UPDATE`) inside the transaction, assigns monotonic `user_chain_seq` (`1, 2, ...`), and sets `prev_event_hash` from that user's prior event (or `"0" * 64` for `user_chain_seq == 1`). Canonical hash covers `{id, user_id, user_chain_seq, prev_event_hash, fiduciary_id, transferee_fiduciary_id, user_consent_id, notice_version_id, correlation_id, idempotency_key, action, processing_basis, legitimate_use_subground, service_criticality, retention_constraint, notice_snapshot_hash, sharing_metadata, before_state, after_state, webhook_status, created_at}` — capturing consents given/denied (`CONSENT_DENIED`)/withdrawn, Sec 7(a) `INDICATE_NON_CONSENT`, full retrievable versioned notices (`consent_notices`), and sharing records.
2. **Independent Audit Hash-Root Anchoring (`audit_hash_roots`):** Periodic and on-export checkpoints sign `(user_id, max_user_chain_seq, merkle_or_chain_root)` with Ed25519 and mirror the root to `AUDIT_ANCHOR_WORM_URI` (explicitly marked simulated local checkpoint when external WORM storage is absent).
3. **Multi-Key Rotation Export:** `AuditExportJson` returns `receipt_public_keys: Record<string, string>` keyed by `consent_receipts.key_id` plus full retrievable `notices: Record<string, NoticeRecord>`.
4. **Programmatic PDF Export (`F-02`):** Uses **ReportLab** (`SimpleDocTemplate` / canvas drawing) with zero HTML/CSS parsing and zero URL fetching, preventing XSS-in-PDF, SSRF, and `/proc/self/environ` local file disclosure. Export route enforces `5 req/min/user` rate limit and caps synchronous PDF rendering at `500` events per export.
5. **Immutable Ledger Preservation During Demo Reset (`F-06`, ADR-013):** `aether_app` NEVER receives `UPDATE` or `DELETE` privileges on `audit_events`, `consent_receipts`, `consent_notices`, or `audit_hash_roots`. CI/E2E clean wipes execute via an external owner-role CLI script (`scripts/reset_demo_db.py`), while `aether_app` retains strict `SELECT, INSERT` immutability (`NEG-11`).

### 1.4 AI Scanner Streaming, Fail-Closed Privacy Gates & Logging Hygiene (`F-05`, `F-07`, `F-12`, Phase 2.1)
1. **Zero-Disk RAM Streaming:** `POST /api/notice/analyze` reads multipart uploads via bounded `request.stream()` parser directly into `io.BytesIO` (`<= 5,242,880` bytes), bypassing Starlette `UploadFile`'s 1 MB temp-file disk spooler completely.
2. **Fail-Closed PII & OCR Privacy Guard (`503 AI_PRIVACY_GUARD_UNAVAILABLE`):** Both regex/checksum `pii_scrubber` and local OCR bounding-box pixel masking (`OCR_PII_MASKING_ENABLED=true`) MUST succeed before any external Gemini call on user uploads or custom text. If `OCR_PII_MASKING_ENABLED=false` OR any scrubber/OCR exception occurs, requests **fail closed** (`503 AI_PRIVACY_GUARD_UNAVAILABLE`) — external Gemini NEVER receives unmasked personal documents.
3. **Fail-Closed Provider Privacy Gate (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`):** When `GEMINI_TIER_MODE == "hackathon_synthetic_demo"` OR `AI_DPA_VERIFIED != true`, external Gemini calls for user-uploaded files or arbitrary custom text are blocked fail-closed (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`); only static `sample_preset` synthetic fixtures (or non-prod `SYNTHETIC_DEMO_ONLY=true` synthetic test fixtures) may run.
4. **Two-Pass PII Scrubbing:** `pii_scrubber` (matching Latin + Devanagari numerals `[०-९]`) runs both **pre-Gemini** and **post-Gemini** over `GeminiRawNoticeOutput` before persisting `notice_analyses` or returning JSON.
5. **Global Error & OTel Hygiene:** Custom FastAPI `RequestValidationError` handler strips `"input"` values; `500` handler hides tracebacks; `structlog` & OTel span processors scrub headers, cookies, bodies, and SQL bind parameters.

---

## 2. Phase 3 Security Acceptance Gates (`GATE-01` – `GATE-26`)

| Gate | Domain | Concrete Pass/Fail Criterion |
|---|---|---|
| **GATE-01** | JWT Isolation | Separate `CITIZEN_JWT_SIGNING_SECRET` & `ADMIN_JWT_SIGNING_SECRET`, pinned `HS256`, bounded `exp`, Redis `jti` revocation verified. |
| **GATE-02** | Cookies & CSRF | `HttpOnly`, `SameSite=Lax`, `Secure`/`__Host-` (HTTPS), `Origin` + `X-Aether-CSRF` enforced on all cookie-auth mutations. |
| **GATE-03** | CORS Allowlist | Exact `citizen-web` / `admin-web` origins only; `allow_credentials=True`; zero wildcard `*`. |
| **GATE-04** | Demo Lockout | `/api/auth/demo-login` and `/api/admin/demo/reset` return `404`/`403` when `DEMO_MODE_ENABLED=false`. |
| **GATE-05** | IDOR Guard | `403` enforced on all `{user_id}` paths AND `GET /api/audit/receipts/{receipt_id}/verify`. |
| **GATE-06** | Admin RBAC | `DPO_VIEWER`, `AUDITOR`, `ADMIN` enforced & OpenAPI-documented; zero endpoints mutate `user_consents`. |
| **GATE-07** | Browser Headers | CSP (`frame-ancestors 'none'`, no `unsafe-eval`), `X-Content-Type-Options: nosniff`, `Referrer-Policy` verified. |
| **GATE-08** | Zero Raw PII | Zero raw phone/Aadhaar/PAN/bank/GPS columns or log entries; enum `reason_code` only. |
| **GATE-09** | Phone HMAC | E.164 normalization + `HMAC-SHA-256(PHONE_PEPPER_KEY_V*, ...)` + atomic key-version rotation lock. |
| **GATE-10** | Pairwise Subject | `HMAC-SHA-256(PAIRWISE_SUBJECT_KEY, f"{slug}:{user_id}")` verified (`!= user_id`). |
| **GATE-11** | Error/OTel Hygiene | Global 422/500 & OTel scrubbers strip rejected inputs, headers, stack traces, and secrets. |
| **GATE-12** | Audit Chain & Keys | Per-user `(user_id, user_chain_seq)` chain verifies 100% offline; `receipt_public_keys` supports multi-key rotation. |
| **GATE-13** | DB Immutability | `aether_app` has `SELECT, INSERT` only + `BEFORE UPDATE OR DELETE` trigger + `ON DELETE RESTRICT`; `NEG-11` passes. |
| **GATE-14** | Retention Separation | Toggle never deletes; `delete-request` blocks `GRANTED` (`409`) and `FIDUCIARY_LEGAL_HOLD` (`422` + `DELETION_BLOCKED_BY_LEGAL_HOLD`). |
| **GATE-15** | TTL Purge | Scheduled jobs enforce `notice_analyses.expires_at` (`+30d`) and `simulator_nonces.expires_at` (`+600s`). |
| **GATE-16** | Directional Webhook Crypto | Separate outbound vs inbound `kid` keyrings (`X-Webhook-Key-Id`), constant-time `HMAC-SHA-256` over raw bytes, `±300s`, Redis & simulator nonce replay cache, `Idempotency-Key` lock, `REVOKED` -> `401 KEY_REVOKED`. |
| **GATE-17** | Tenant & SSRF Guard | `/api/webhooks/fiduciary-ack` enforces `consent.fiduciary.slug == payload.fiduciary_slug`; webhook URLs strictly allowlisted with `follow_redirects=False`. |
| **GATE-18** | Safe PDF Export | Programmatic **ReportLab** PDF export passes XSS/SSRF/file-read tests, capped at `500` rows & `5 req/min/user`. |
| **GATE-19** | RAM-Only Upload | Custom `request.stream()` `BytesIO` handles 1–5 MB uploads with **0** files written in `/tmp/`. |
| **GATE-20** | Fail-Closed OCR & Post-Scrub | Mandatory fail-closed OCR/PII scrubbing (`503 AI_PRIVACY_GUARD_UNAVAILABLE` if disabled/errors) + Step 7 `pii_scrubber` over Gemini JSON output; zero unmasked forwarding. |
| **GATE-21** | Prompt & File Matrix | `INT-01..10`, tag breakout, white-on-white PDF, `.svg`/`.exe`/bomb/`>10p`/JS PDF rejected cleanly with `mutated_consents == false`. |
| **GATE-22** | Supply Chain & Rate Limit | Zero frontend secrets, blocked `shadcn` absent, Redis-backed rate limits active, `pip-audit`/`npm audit`/secret scan green. |
| **GATE-23** | Processing Ground & Sec 7(a) | Orthogonal `processing_basis`, `service_criticality`, `retention_constraint` enforced: `WITHDRAW`/`DENY` target `CONSENT` only; Sec 7(a) `SEC_7A_VOLUNTARY` allows distinct `INDICATE_NON_CONSENT`; non-discretionary Sec 7(b)-(j) reject (`422 NON_DISCRETIONARY_STATUTORY_GROUND`). |
| **GATE-24** | Key Rotation & Compromise | Directional `kid` rotation (`ACTIVE` -> `VERIFY_ONLY_GRACE`), immediate `REVOKED`, and emergency compromise pause (`DELIVERIES_PAUSED_KEY_COMPROMISE`) tested end-to-end (`NEG-22`). |
| **GATE-25** | Independent Anchoring & 7-Yr Notices | `audit_hash_roots` checkpoint creation & offline verification (`anchor_verified`, explicitly marked simulated in local mode), immutable `consent_notices` (`GET /api/notices/{id}` & `AuditExportJson.notices`), Rule 4 `CONSENT_DENIED`, and non-PII `sharing_metadata` verified (`NEG-24`). |
| **GATE-26** | Provider Privacy Gate | `GEMINI_TIER_MODE=hackathon_synthetic_demo` or `AI_DPA_VERIFIED!=true` fails closed (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`) on custom user files/text while allowing curated `sample_preset` synthetic fixtures (`NEG-23`). |
