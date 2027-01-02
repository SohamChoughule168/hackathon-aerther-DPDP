# API Contracts Specification — AETHER '27

**Owner:** `backend-engineer`, `aether-architect`, `admin-console-engineer`
**Date:** 31 December 2026
**Companion Machine Spec:** [openapi.yaml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/openapi.yaml)
**Base URLs:**
* Consent Manager API (`services/api`): `http://localhost:8000` (API version header: `X-API-Version: 2027-01`)
* Fiduciary Simulator Service (`services/fiduciary-simulator`): `http://localhost:8001`

---

## 1. Cross-Cutting Standards

### Authentication, CSRF, CORS & Authorization
* **Citizen Session:** `HttpOnly`, `SameSite=Lax` (`Secure` + `__Host-` on HTTPS), signed with `CITIZEN_JWT_SIGNING_SECRET` (`aud: "aether-citizen"`, `exp <= 2h`, `jti` checked against Redis logout denylist) in cookie `aether_citizen_session` or `Authorization: Bearer <token>`.
  * **IDOR Prevention (ADR-012):** Every `{user_id}` route asserts `current_user.id == path_user_id`, AND `GET /api/audit/receipts/{receipt_id}/verify` asserts `receipt.user_id == current_user.id` (`403 FORBIDDEN` on mismatch).
* **Admin Session:** Separate JWT realm (`aether_admin_session`) signed with distinct `ADMIN_JWT_SIGNING_SECRET` (`aud: "aether-admin"`, `exp <= 30m`) and role in `{"DPO_VIEWER", "AUDITOR", "ADMIN"}`. Citizens receive `403` on `/api/admin/*`.
* **CSRF & CORS Defense:** State-changing cookie-auth requests validate `Origin`/`Referer` against `CORS_ALLOWED_ORIGINS` (never `*`, `allow_credentials=True`) AND require custom header `X-Aether-CSRF`.
* **Webhook Authentication (Separate Inbound/Outbound Keys & `kid`):** `X-Webhook-Key-Id: <kid>`, `X-Webhook-Signature: t=<unix_ts>,kid=<kid>,v1=<hex_hmac_sha256>`, `X-Webhook-Id: <uuid_v4>` (replay cache in simulator & Redis), `Idempotency-Key: <string>`. Outbound keys sign Consent Manager → Fiduciary; distinct inbound keys sign Fiduciary ACK → Consent Manager; `REVOKED` `kid`s fail closed with `401 KEY_REVOKED`.
* **Global Validation Error Hygiene:** FastAPI overrides `RequestValidationError` & `500` handlers globally so rejected raw `"input"` values and stack traces are never logged or returned.

### Standardized Error Envelope
All `4xx`/`5xx` responses return strict JSON with zero stack traces, SQL strings, or PII:
```json
{
  "error": {
    "code": "MANDATORY_PURPOSE_CANNOT_WITHDRAW",
    "message": "Mandatory service or statutory retention purposes cannot be withdrawn via toggle.",
    "correlation_id": "8e1f0a12-4b67-4c11-9d21-77a900112233",
    "details": {
      "purpose_code": "JIO_TELECOM_KYC",
      "legal_hold_basis": "DPDP Sec 8(7) + DoT License Condition"
    }
  }
}
```

### Rate Limits (Redis 7 Distributed Token Bucket)
* `POST /api/notice/analyze`: `10 requests / minute / user` (Gemini cost & abuse protection).
* `GET /api/audit/export/{user_id}`: `5 requests / minute / user` (PDF capped at `500` events/export).
* `POST /api/consents/toggle`, `POST /api/consents/delete-request`: `30 requests / minute / user`.
* `POST /api/auth/demo-login`, `POST /api/admin/auth/login`: `10 requests / minute / IP`.
* `POST /api/webhooks/fiduciary-ack`, `POST /mock/{company}/webhook/consent`: `120 requests / minute / tenant`.

---

## 2. Blueprint Core Endpoints (Mandatory Preservation)

### 2.1 `GET /api/dashboard/{user_id}` (Screen 1 — My Data Footprint)
* **Purpose:** Returns citizen's illustrative **Privacy Exposure Index** (bounded `[0, 100]`, non-regulatory, lower = less modeled exposure) with itemized factor breakdown, summary counters, and the 3 simulated fiduciary cards (`Reliance`, `BEST`, `Tata`) with optional filters (`?company=reliance&severity=HIGH`).
* **Auth:** Citizen JWT (`sub == user_id`).
* **Query Params:** `company` (`reliance | best | tata`, optional), `severity` (`LOW | MEDIUM | HIGH | CRITICAL | LEGAL_HOLD`, optional), `lang` (`en | hi | mr`, optional override).
* **Response (`200 OK`):**
```json
{
  "user_id": "11111111-1111-4111-8111-111111111111",
  "preferred_lang": "en",
  "prototype_notice": {
    "is_registered_consent_manager": false,
    "fiduciary_integrations_mode": "SIMULATED_ONLY"
  },
  "privacy_exposure_index": {
    "index": 28,
    "scale_min": 0,
    "scale_max": 100,
    "direction": "LOWER_IS_LESS_EXPOSURE",
    "is_regulatory_metric": false,
    "methodology_note": "Illustrative heuristic index (0-100); not a DPDP regulatory compliance rating.",
    "breakdown": [
      { "factor": "ACTIVE_OPTIONAL_CONSENTS", "count": 3, "delta": 12 },
      { "factor": "ACTIVE_HIGH_RISK_FLAGS", "count": 2, "delta": 16 },
      { "factor": "UNRESOLVED_WEBHOOK_DLQ", "count": 0, "delta": 0 }
    ]
  },
  "summary": {
    "connected_fiduciaries": 3,
    "active_optional_consents": 3,
    "mandatory_or_legal_hold_count": 4,
    "risk_flag_count": 3
  },
  "fiduciaries": [
    {
      "id": "22222222-2222-4222-8222-222222222201",
      "slug": "reliance",
      "name": "Reliance — Jio / Retail (Simulator)",
      "category": "Telecom & Retail",
      "dpdp_score": 68,
      "is_simulator": true,
      "active_optional_count": 1,
      "mandatory_count": 1,
      "legal_hold_count": 1,
      "risk_flag_count": 2,
      "highest_risk_severity": "HIGH",
      "last_webhook_status": "ACKNOWLEDGED"
    }
  ]
}
```

### 2.2 `GET /api/fiduciaries/{fid}/consents` (Screen 2 — Company Detail View)
* **Purpose:** Returns fiduciary metadata, mini data-flow graph nodes/edges (`nodes`, `edges`), localized purpose cards categorized as `Active (Required)`, `Optional`, `Legal Hold`, `Risk Flag` alongside strictly separated orthogonal fields **`processing_basis`** (`CONSENT` | `LEGITIMATE_USE`), **`legitimate_use_subground`** (`NONE` | `SEC_7A_VOLUNTARY` | ...), **`service_criticality`** (`OPTIONAL` | `ESSENTIAL_FOR_SERVICE`), **`retention_constraint`** (`NONE_BEYOND_RULE4_AUDIT` | `STATUTORY_RETENTION_HOLD`), three-bullet explanations in requested language (`en`/`hi`/`mr`), and current multi-dimensional lifecycle states.
* **Auth:** Citizen JWT (resolves `user_id` strictly from JWT `sub`).
* **Query Params:** `lang` (`en | hi | mr`), `category` (optional UI filter).
* **Path Param:** `{fid}` accepts UUID (`fiduciaries.id`) or canonical slug (`reliance`, `best`, `tata`).
* **Response (`200 OK`):** Includes `fiduciary`, `data_flow_graph` (nodes + edges for React Flow), and `purposes[]` with `processing_basis`, `legitimate_use_subground`, `service_criticality`, `retention_constraint`, `notice_version_id`, `localized_summary.bullets[3]`, `is_mandatory`, `ui_classifications[]`, `consent_status`, `processing_status`, `deletion_status`, `retention_status`, `legal_hold_reason`, `legal_hold_basis`, `legal_hold_expires_at`, and `last_webhook_status`.

### 2.3 `POST /api/consents/toggle` (Screen 2 — Grant / Deny / Withdraw / Sec 7(a) Indicate Non-Consent)
* **Purpose:** Atomically executes Section 6 consent transitions (`GRANT`, `DENY`, `WITHDRAW` where `processing_basis == 'CONSENT'`) OR DPDP Act Section 7(a) indication of non-consent / cessation (`INDICATE_NON_CONSENT`, alias `REQUEST_CESSATION`, where `processing_basis == 'LEGITIMATE_USE'` AND `legitimate_use_subground == 'SEC_7A_VOLUNTARY'`), records an immutable `audit_events` entry referencing the full retrievable 7-year `consent_notices` record (`notice_version_id` + `notice_snapshot_hash`), and enqueues an HMAC-signed webhook via `webhook_deliveries` outbox.
* **Auth:** Citizen JWT (`sub` must own `user_consent` or target user).
* **Headers:** `Idempotency-Key` (required, UUID/string max 128 chars).
* **Request Body:**
```json
{
  "purpose_id": "33333333-3333-4333-8333-333333333302",
  "action": "WITHDRAW",
  "reason_code": "EXCESSIVE_PROFILING"
}
```
*(Fixed `reason_code` enum `NO_LONGER_NEEDED | PRIVACY_CONCERN | EXCESSIVE_PROFILING | PREFER_ALTERNATIVE | OTHER` replaces raw free-text so zero PII can enter immutable 7-year `audit_events`; `action` supports `GRANT | DENY | WITHDRAW | INDICATE_NON_CONSENT | REQUEST_CESSATION`.)*
* **Validation & Error Codes:**
  * `400 INVALID_ACTION`: Action must be `GRANT`, `DENY`, `WITHDRAW`, `INDICATE_NON_CONSENT`, or `REQUEST_CESSATION`.
  * `404 CONSENT_PURPOSE_NOT_FOUND`.
  * `409 ALREADY_IN_TARGET_STATE` or `IDEMPOTENCY_CONFLICT` (same key, different body).
  * `422 USE_INDICATE_NON_CONSENT_FOR_SEC7A`: Rejects `WITHDRAW`/`GRANT`/`DENY` on `SEC_7A_VOLUNTARY` `LEGITIMATE_USE` (directs client to distinct Sec 7(a) `INDICATE_NON_CONSENT` action).
  * `422 NON_DISCRETIONARY_STATUTORY_GROUND`: Rejects withdrawal/non-consent ONLY on non-discretionary Sec 7(b)–(j) statutory legal duties (`SEC_7E_LEGAL_DUTY`, etc.), returning legal basis and retention constraint notice.
* **Response (`202 Accepted` for withdrawal / Sec 7(a) non-consent pending ACK, or `200 OK` for `DENY` / `GRANT` / idempotent replay):**
```json
{
  "user_consent_id": "44444444-4444-4444-8444-444444444402",
  "correlation_id": "8e1f0a12-4b67-4c11-9d21-77a900112233",
  "processing_basis": "CONSENT",
  "legitimate_use_subground": "NONE",
  "service_criticality": "OPTIONAL",
  "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
  "consent_status": "WITHDRAWAL_REQUESTED",
  "processing_status": "PAUSED",
  "deletion_status": "NONE",
  "retention_status": "STATUTORY_AUDIT_7YR",
  "webhook_delivery_status": "PENDING",
  "updated_privacy_exposure_index": 16,
  "audit_event_id": "55555555-5555-4555-8555-555555555510",
  "notice_version_id": "66666666-6666-4666-8666-666666666602",
  "disclaimer": "Withdrawal stops processing upon simulated fiduciary confirmation. Records subject to legal retention constraints are not automatically deleted."
}
```

### 2.4 `POST /api/notice/analyze` (Screen 3 — AI Privacy Notice & Screenshot Scanner)
* **Purpose:** Accepts uploaded image/PDF (`multipart/form-data`) OR pasted notice text (`application/json`), validates & scrubs PII in memory, analyzes with Gemini, and returns a **Reviewable Draft Card** without mutating `user_consents`.
* **Auth:** Citizen JWT.
* **Constraints:** Allowed MIME types: `image/png`, `image/jpeg`, `image/webp`, `application/pdf`; max file size `5 MB`; max text `30,000` chars; `output_lang ∈ {'en', 'hi', 'mr'}`.
* **Error Codes:** `413 PAYLOAD_TOO_LARGE`, `415 UNSUPPORTED_MEDIA_TYPE`, `422 EMPTY_OR_UNREADABLE_NOTICE`, `429 RATE_LIMIT_EXCEEDED`, `503 AI_PRIVACY_GUARD_UNAVAILABLE` (fail-closed if scrubber/OCR fails), `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET` (fail-closed if non-ZDR free tier on user uploads), `503 AI_PROVIDER_UNAVAILABLE`.
* **Response (`200 OK`):** Full structured JSON matching `AI_DOCUMENT_INTELLIGENCE_SPEC.md` (with `extracted_data_categories`, `declared_purposes`, `detected_issues` separating `evidence_quote` from `interpretation`, `overall_risk_score`, `requires_human_review`, `localized_explanation`, `reviewable_draft_card`, and `mutated_consents: false`).

### 2.5 `GET /api/audit/export/{user_id}` (Screen 4 — Downloadable Verifiable Export)
* **Purpose:** Generates a signed JSON or PDF export of the citizen's chronological consent timeline, state transitions, webhook ACK references, and hash-chain proofs.
* **Auth:** Citizen JWT (`sub == user_id`).
* **Query Params:** `format=json|pdf` (default `json`), `fiduciary_slug` (optional filter).
* **Response (`200 OK`):**
  * `format=json`: `application/json` with `Content-Disposition: attachment` containing `export_metadata` (prototype disclaimer + scope of proof), `receipt_public_keys` (map of `key_id -> Ed25519 public key`), `anchor_proof` (`audit_hash_roots` independent signed root), `chain_integrity_verified: true`, `notices` (full retrievable 7-year `consent_notices` map keyed by `notice_version_id` accompanying/preceding requests), `events[]` (with `user_id`, `user_chain_seq`, `processing_basis`, `legitimate_use_subground`, `service_criticality`, `retention_constraint`, `notice_version_id`, `notice_snapshot_hash`, `sharing_metadata`, `user_consent_id`, `correlation_id`, `idempotency_key`, `event_hash`, `prev_event_hash`, `ed25519_signature`, `simulator_tx_ref`).
  * `format=pdf`: `application/pdf` generated programmatically via **ReportLab** (zero HTML/CSS/file fetcher) with watermark/disclaimer header, verification hash fingerprint, and human-readable timeline (max 500 events/export).

### 2.6 `POST /mock/{company}/webhook/consent` (Fiduciary Simulator Service — Port 8001)
* **Purpose:** Multi-tenant simulator endpoint (`company ∈ {reliance, best, tata}`) verifying inbound HMAC-SHA-256 webhooks from the Consent Manager using `(company, OUTBOUND, kid)` keyring, enforcing replay & idempotency checks, updating virtual processing state (`ACTIVE -> PAUSED -> DELETED` or `LEGAL_HOLD_LOCKED`), and returning an ACK receipt signed with `(company, INBOUND, ACTIVE kid)`.
* **Auth:** `X-Webhook-Key-Id` (`kid`), `X-Webhook-Signature` (per-company outbound `kid` HMAC), `X-Webhook-Id` (UUID nonce), `Idempotency-Key`.
* **Error Codes:** `401 MISSING_OR_INVALID_SIGNATURE`, `401 KEY_REVOKED`, `401 TIMESTAMP_OUT_OF_WINDOW`, `403 TENANT_MISMATCH`, `409 REPLAY_DETECTED`, `409 IDEMPOTENCY_CONFLICT`, `503 SIMULATED_TRANSIENT_FAILURE`.

---

## 3. Supporting Endpoints Required for Complete 4-Screen & Lifecycle Coverage

| Route | Method | Screen / Caller | Purpose |
|---|---|---|---|
| `/api/auth/demo-login` | `POST` | Citizen Web Login | Issues `HttpOnly` JWT for demo/synthetic user using keyed `phone_hash` lookup (never persists raw phone) |
| `/api/auth/me` | `GET` | Citizen Web Shell | Returns current `user_id`, `display_alias`, `preferred_lang` |
| `/api/auth/logout` | `POST` | Citizen Web Shell | Clears session cookie |
| `/api/users/{user_id}/preferences` | `PATCH` | Global Header | Persists `preferred_lang` (`en | hi | mr`) |
| `/api/consents/delete-request` | `POST` | Screen 2 | Separate erasure request flow; enforces `WITHDRAWN` precondition and `LEGAL_HOLD_ACTIVE` block (`422`) |
| `/api/audit/history/{user_id}` | `GET` | Screen 4 | Paginated timeline JSON (`?page=1&limit=20&fiduciary=reliance&status=ACKNOWLEDGED`) |
| `/api/audit/receipts/{receipt_id}/verify` | `GET` | Screen 4 | Recomputes canonical payload hash & verifies Ed25519 signature + audit hash-chain link |
| `/api/audit/verify-chain/{user_id}` | `GET` | Screen 4 | Walks all `audit_events` for user verifying continuous `prev_event_hash -> event_hash` chain, Merkle proof, and external WORM anchor status |
| `/api/audit/roots/{user_id}` | `GET` | Screen 4 / External Anchor | Returns signed `audit_hash_roots` checkpoints & external WORM anchor refs for independent verification |
| `/api/audit/checkpoints` | `GET` | Screen 4 | Lists global Merkle checkpoints covering the citizen's events |
| `/api/audit/checkpoints/{checkpoint_id}` | `GET` | Screen 4 | Retrieves full signed manifest, delivery status, object generation, and WORM retention details |
| `/api/audit/checkpoints/{checkpoint_id}/verify` | `POST` | Screen 4 | Verifies manifest digest, Ed25519 signature (historical keys), checkpoint link, and optional external read-back (`?verify_external=true`) |
| `/api/audit/events/{audit_event_id}/proof` | `GET` | Screen 4 | Retrieves self-contained domain-separated Merkle inclusion proof and signed manifest bundle for one event |
| `/api/audit/anchor/health` | `GET` | Screen 4 | Returns non-secret external anchoring configuration check, active key ID/trust level, and pending/verified counts |
| `/api/admin/audit/anchors` | `GET` | Admin Web (`supporting`) | Monitors external WORM anchor provider, region, key lifecycle, and checkpoint delivery table (zero raw PII) |
| `/api/admin/audit/anchors/seal` | `POST` | Admin Web (`AUDITOR/ADMIN`) | Seals un-checkpointed events into the next global Merkle checkpoint |
| `/api/admin/audit/anchors/{delivery_id}/retry` | `POST` | Admin Web (`AUDITOR/ADMIN`) | Safely retries failed or verification-failed external WORM checkpoint deliveries |
| `/api/notices/{notice_version_id}` | `GET` | Screen 4 / Audit Viewer | Retrieves full immutable 7-year versioned `consent_notices` record accompanying/preceding a consent action |
| `/api/notice/analyses/{user_id}` | `GET` | Screen 3 | Lists recent non-PII AI scan draft cards for the citizen |
| `/api/webhooks/fiduciary-ack` | `POST` | Fiduciary Simulator | Receives asynchronous HMAC-signed ACK callbacks (verified via `(fiduciary_slug, INBOUND, kid)`); finalizes `WITHDRAWN`/`STOPPED` or `SIMULATED_DELETED` |
| `/api/health` | `GET` | Docker / CI | Health & DB/Redis connectivity + degraded summary |
| `/api/ready` | `GET` | Docker / CI | Deep readiness (`503` if DB or strict Redis unavailable; discloses `degraded_reasons`, worker heartbeat, AI circuit, DLQ/anchor counts) |
| `/api/admin/auth/login` | `POST` | Admin Web (`supporting`) | RBAC operator login (`DPO_VIEWER`, `AUDITOR`, `ADMIN`) |
| `/api/admin/system/resilience` | `GET` | Admin Web (`DPO_VIEWER`/`AUDITOR`/`ADMIN`) | Operational telemetry: DB/Redis latencies, worker heartbeat, webhook/anchor queues, per-fiduciary & AI circuit states, redacted failure log |
| `/api/admin/fiduciaries/health` | `GET` | Admin Web (`supporting`) | Simulated fiduciary uptime, ACK latency, DLQ counts |
| `/api/admin/webhooks/deliveries` | `GET` | Admin Web (`supporting`) | Inspect outbox deliveries, HTTP codes, retries |
| `/api/admin/webhooks/{delivery_id}/retry` | `POST` | Admin Web (`AUDITOR`/`ADMIN`) | Re-queue failed/stalled webhook safely with `Idempotency-Key` & immutable `ADMIN_WEBHOOK_DLQ_RETRY` audit event |
| `/api/admin/webhooks/keys/rotate` | `POST` | Admin Web (`ADMIN`) | Rotate directional `kid` (`ACTIVE -> VERIFY_ONLY_GRACE`) |
| `/api/admin/webhooks/keys/{kid}/revoke` | `POST` | Admin Web (`ADMIN`) | Emergency revocation (`REVOKED` zero grace) + pause tenant outbox |
| `/api/admin/audit/events` | `GET` | Admin Web (`supporting`) | Read-only pseudonymous audit ledger inspection (zero raw PII) |
| `/api/admin/simulator/{company}/faults` | `PATCH` | Admin Web (`ADMIN`) | Proxy/toggle simulator fault injection (`force_503`, `force_429`, `retry_after_seconds`, `artificial_delay_ms`, `force_bad_ack_sig`) for QA/demo |
| `/api/admin/demo/reset` | `POST` | Admin Web (`ADMIN`) | Non-prod (`APP_ENV in local/test` & `DEMO_MODE_ENABLED`) demo profile reset (never weakens `aether_app` DB immutability trigger) |
