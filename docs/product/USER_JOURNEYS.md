# User Journeys & End-to-End Flows — AETHER '27

**Document Owner:** Frontend Engineer & Accessibility Specialist  
**Phase:** Phase 2 End-to-End Interaction & Recovery Specification  
**Date:** 31 December 2026  
**Status:** Authoritative Journey Specification (Zero Application Code — Blueprint & Contract Aligned)  
**Aligned Sources:** [SCREEN_SPECIFICATIONS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/SCREEN_SPECIFICATIONS.md) · [PRODUCT_REQUIREMENTS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/PRODUCT_REQUIREMENTS.md) · [API_CONTRACTS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/API_CONTRACTS.md) · [openapi.yaml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/openapi.yaml) · [DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md) · [THREE_MINUTE_DEMO_STORYBOARD.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/demo/THREE_MINUTE_DEMO_STORYBOARD.md)

---

## Journey Index

| ID | Journey Name | Actor | Primary App & Screens |
|---|---|---|---|
| **UJ-01** | Citizen Onboarding & Demo Login (Data-Blind Entry) | Ordinary Citizen | `citizen-web` (`/`) |
| **UJ-02** | Footprint Inspection, Exposure Breakdown & Filtering | Ordinary Citizen | `citizen-web` (`/`) |
| **UJ-03** | 1-Tap Reliance Marketing Withdrawal + Live ACK + Exposure `28 -> 16` | Ordinary Citizen | `citizen-web` (`/fiduciaries/reliance`) |
| **UJ-04** | Legal-Hold Deletion Check on Jio KYC / Tata Power vs. Eligible Erasure | Ordinary Citizen | `citizen-web` (`/fiduciaries/reliance`, `/fiduciaries/tata`) |
| **UJ-05** | AI Privacy Notice & Screenshot Scanning in Hindi & Marathi | Ordinary Citizen | `citizen-web` (`/scanner`) |
| **UJ-06** | Cryptographic Receipt Verification & Verifiable JSON/PDF Export | Ordinary Citizen | `citizen-web` (`/history`) |
| **UJ-07** | Supporting DPO / Auditor Console: DLQ Retry & Hash-Chain Verification | DPO / Auditor (`ADMIN` / `AUDITOR`) | `admin-web` (`/`, `/webhooks`, `/audit`) |
| **UJ-08A** | Error Recovery: Simulator `503` Outage, Backoff Retry & Idempotency | Citizen + Outbox + Simulator | `citizen-web` + `api` + `fiduciary-simulator` |
| **UJ-08B** | Error Recovery: AI Scanner `429` Rate Limit, `503` Outage & Validation | Ordinary Citizen | `citizen-web` (`/scanner`) |
| **UJ-08C** | Error Recovery / Continuity: Mid-Session Language Switch (`EN -> HI -> MR`) | Ordinary Citizen | `citizen-web` (Global Header -> Screens 1–4) |

---

## UJ-01: Citizen Onboarding & Demo Login (Data-Blind Entry)

* **Actor:** Ordinary Indian Citizen (or Hackathon Judge evaluating as seeded demo user **Aarav** or **Priya**).
* **Preconditions:** Browser visits `http://localhost:3000/` without an active `aether_citizen_session` cookie.
* **Data-Blindness Guarantee:** No raw phone number, Aadhaar, PAN, email, or password is requested or persisted (ADR-003, WCAG 3.3.8 accessible authentication).

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Opens `/` in browser. | `GET /api/auth/me` returns `401 Unauthorized`. | Renders non-dismissible **Prototype & Simulator Disclosure Banner** and inline **Citizen Demo Session Gate** (within `/`, preserving strictly 4 MVP routes). |
| 2 | Optionally selects preferred initial language (`EN` / `हिन्दी` / `मराठी`) on the entry card (`44x44px` buttons). | Updates UI bundle & `<html lang>` locally before login. | Entire gate text updates cleanly without truncation or layout shift. |
| 3 | Clicks **"Continue as Demo Citizen (Aarav)"** (or `"Priya"`). | `POST /api/auth/demo-login` (`{ "demo_profile": "aarav_demo", "preferred_lang": "en" }`). Backend looks up `users` row via keyed `phone_hash` (`HMAC-SHA-256`) and returns random UUIDv4 `users.id` inside `HttpOnly`, `SameSite=Lax` signed JWT cookie `aether_citizen_session`. | Loading spinner inside button (`aria-busy="true"`). Upon `200 OK`, gate smoothly transitions to Screen 1 (`/`), calling `GET /api/dashboard/{user_id}` with IDOR ownership check (`sub == user_id`). |

---

## UJ-02: Footprint Inspection, Exposure Breakdown & Filtering

* **Actor:** Ordinary Citizen (**Aarav**), authenticated at `/`.
* **Preconditions:** Seeded demo state active (`Illustrative Privacy Exposure Index = 28/100`, non-regulatory; maps to `100 - 28 = 72/100` inverse sample figure).

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Lands on Screen 1 (**My Data Footprint**). | `GET /api/dashboard/{user_id}` reads `fiduciaries`, `consent_purposes`, `user_consents`, `webhook_deliveries` and deterministically computes exposure index (`28/100`). | Index ring shows `28 / 100` (Lower = Less Exposure, non-regulatory). Summary bar shows `3` Connected Simulators, `3` Active Optional Consents, `4` Required / Non-Consent Bases, `3` Active Risk Flags. Three cards render (**Reliance**, **BEST**, **Tata**), each clearly badged `Simulator`. |
| 2 | Clicks **"Why is my exposure 28/100?"** button (`>= 44x44px`). | Reads `privacy_exposure_index.breakdown` already returned in dashboard payload (zero extra waterfall request). | Radix `Dialog` / Breakdown Drawer opens (focus trapped inside). Lists: Baseline `0`, Active Optional Consents `3` (`+12`), Active High-Risk Flags `2` (`+16`), Unresolved Webhook DLQ `0` (`0`), Non-Optional / Statutory Grounds (`LEGITIMATE_USE`, `ESSENTIAL_FOR_SERVICE`, `STATUTORY_RETENTION_HOLD`: `0`). Closes cleanly on `Escape` returning focus to trigger button. |
| 3 | Clicks **`High`** severity filter chip, then **`Reliance`** company chip. | Dispatches `GET /api/dashboard/{user_id}?company=reliance&severity=HIGH`. | Card grid filters to **Reliance — Jio / Retail (Simulator)** showing `2` Risk Flags (`HIGH` — 1 Active on Retail Loyalty + 1 Inactive on Partner SMS), `1` Optional Active, `1` Required, `1` Legal Hold. Screen reader `aria-live="polite"` announces `"Showing 1 of 3 simulated companies"`. |
| 4 | Clicks **"Manage Permissions"** on Reliance card. | Next.js `<Link>` navigates to `/fiduciaries/reliance`. | Opens Screen 2 for Reliance with `scroll-margin-top` preventing sticky header overlap. |

---

## UJ-03: One-Tap Reliance Marketing Withdrawal + Live Webhook ACK + Exposure `28 -> 16/100`

* **Actor:** Ordinary Citizen (**Aarav**) on Screen 2 (`/fiduciaries/reliance`).
* **Preconditions:** *Reliance Retail Loyalty & Personalized Offers* (`Optional`, `processing_basis = 'CONSENT'`, `Risk Flag: HIGH`) is seeded as `consent_status = GRANTED`, `processing_status = ACTIVE`.

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Inspects Reliance **Data Flow Diagram** (`@xyflow/react`) or toggles **`Accessible List`** view (`44x44px` control). | `GET /api/fiduciaries/reliance/consents?lang={lang}` returns `fiduciary`, `data_flow_graph`, and `purposes[]` (with explicit orthogonal `processing_basis`, `service_criticality`, `retention_constraint`). | Sees `Citizen Consent Manager` connected to `Reliance Retail Loyalty & Ads` (`CONSENT`, `ACTIVE`) and `Jio Telecom KYC` (`LEGITIMATE_USE / SEC_7E_LEGAL_DUTY`, `STATUTORY_RETENTION_HOLD`, `ACTIVE` + `LEGAL HOLD`). Keyboard users navigate list/nodes via `Tab` and zoom controls via `<button>`. |
| 2 | Reads **Reliance Retail Loyalty & Personalized Offers** card (`Optional` + `Basis: CONSENT` + `Risk Flag: HIGH` with icon+text+color) and its 3 plain-language bullets. | Rendered from `localized_summary.bullets[0..2]` and `withdrawal_consequence`. | Clearly understands stopping loyalty profiling affects only processing grounded in this consent and will not interrupt Jio telecom or store billing. |
| 3 | Clicks **"Withdraw Consent & Stop Processing"** (or **"Deny Consent"** when `NOT_GRANTED`). | Opens local Radix `Dialog` confirmation modal (no network call yet). | Modal focus traps onto title: *"Withdraw Consent & Stop Processing"*. Highlights static statutory notice: *"This instructs the simulated fiduciary to pause/stop processing for this purpose. It does NOT immediately erase records subject to legal retention."* |
| 4 | Optionally selects `reason_code` (`EXCESSIVE_PROFILING`, etc.) and clicks **"Confirm Withdrawal"**. | `POST /api/consents/toggle` (`Idempotency-Key: <uuid>`, `X-Aether-CSRF`, `{ purpose_id, action: "WITHDRAW", reason_code }`).<br>Verifies `processing_basis == 'CONSENT'` (`422 INVALID_PROCESSING_BASIS_FOR_WITHDRAWAL` otherwise). Inside **1 ACID DB transaction**: locks & updates `user_consents` (`WITHDRAWAL_REQUESTED`, `PAUSED`, `NONE`, `STATUTORY_AUDIT_7YR`); appends per-user hash-chained `audit_events` (`WITHDRAWAL_REQUESTED`, `notice_snapshot_hash`); inserts `webhook_deliveries` (`PENDING`). Returns `202 Accepted` with `updated_privacy_exposure_index: 16`. | Modal closes, focus returns cleanly to purpose card status region. Live 3-step webhook indicator appears (`Instruction Saved -> Outbound Webhook Dispatched -> Awaiting Inbound ACK`) inside `aria-live="polite"`. |
| 5 | *(Automated async pipeline — 1–2s)* | Outbox worker signs payload with outbound key (`X-Webhook-Key-Id: rel-out-*`, `X-Webhook-Signature: t=...,kid=...,v1=...`, `X-Webhook-Id`, `Idempotency-Key`) -> `POST http://fiduciary-simulator:8001/mock/reliance/webhook/consent`. Simulator verifies outbound HMAC, non-revoked `kid`, ±300s timestamp, nonce, idempotency; moves virtual record `ACTIVE -> PAUSED`; generates `SIM-REL-...`; triggers `POST /api/webhooks/fiduciary-ack` signed with **distinct inbound ACK key** (`rel-in-*`). API verifies inbound `kid` ACK signature, updates `user_consents` (`WITHDRAWN`, `STOPPED`, `ELIGIBLE`), appends `WITHDRAWAL_ACKNOWLEDGED` & `PROCESSING_STOPPED`, issues Ed25519 `consent_receipts`, and anchors checkpoint if scheduled. | Screen 2 poll (`GET /api/fiduciaries/reliance/consents`) catches `ACKNOWLEDGED`: shows all 5 distinct lifecycle states cleanly (`Withdrawn` · `Processing Stopped` · `Eligible for Erasure` · `7-Yr Audit`), button flips to one-tap **`"Grant Consent"`** parity, `SIM-REL-...` appears, and React Flow node turns `STOPPED`. |
| 6 | Navigates back to `/` (**My Data Footprint**). | `GET /api/dashboard/{user_id}` recalculates deterministic exposure index (`2 * 4 [Tata Neu Profiling + Tata Surveys] + 1 * 8 [Tata Neu Profiling HIGH] = 16`). | Illustrative Privacy Exposure Index updates deterministically from **`28/100` to `16/100`** (`-12` exposure drop) with `aria-live="polite"` confirmation banner! |

---

## UJ-04: Legal-Hold Deletion Check on Jio KYC / Tata Power vs. Eligible Erasure

* **Actor:** Ordinary Citizen (**Aarav**) inspecting mandatory statutory records on `/fiduciaries/reliance` and `/fiduciaries/tata`.
* **Preconditions:** *Jio Telecom Service & KYC Compliance* and *Tata Power Utility Billing & Outage Alerts* carry `is_mandatory = true` and `legal_hold_reason != null` (`retention_status = FIDUCIARY_LEGAL_HOLD`).

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Inspects *Jio Telecom Service & KYC Compliance* (`LEGITIMATE_USE` [`SEC_7E_LEGAL_DUTY`] + `STATUTORY_RETENTION_HOLD`) vs *Chalo/BEST Bus Commute Pass* (`LEGITIMATE_USE` [`SEC_7A_VOLUNTARY`], `ESSENTIAL_FOR_SERVICE`). | Rendered with orthogonal badges (`Active (Required)`, Legal Ground `LEGITIMATE_USE`, Criticality `ESSENTIAL_FOR_SERVICE`, Retention Hold if applicable, plus `"View 7-Yr Notice"`). | Statutory Sec 7(e) lock explains `422 NON_DISCRETIONARY_STATUTORY_GROUND`. Conversely, on Sec 7(a) *Chalo/BEST Bus Pass*, citizen CAN click **"Indicate Non-Consent & Stop Processing"** (`INDICATE_NON_CONSENT`) -> warns pass pauses -> signed webhook -> `NON_CONSENT_INDICATED` + `STOPPED`! |
| 2 | Clicks secondary button **"Request Data Deletion"** on the Legal Hold purpose. | Opens Deletion Request confirmation modal showing statutory notice; upon confirmation calls `POST /api/consents/delete-request` (`Idempotency-Key`, `{ purpose_id }`). | API inspects `legal_hold_reason` and `legal_hold_expires_at > now()`. Updates `deletion_status = BLOCKED_BY_LEGAL_HOLD`, appends a legal-hold deletion-block event (`DELETION_BLOCKED_BY_LEGAL_HOLD`) to `audit_events`, and returns `422 Unprocessable Entity` (`LEGAL_HOLD_ACTIVE`). |
| 3 | Reads deletion rejection feedback. | Zero simulator erasure occurs; virtual simulator record remains `LEGAL_HOLD_LOCKED`. | Inline non-dismissible **Legal Hold Protection Banner** (`Marigold Ochre #9A4D00` + `Scale` icon) states exact basis (e.g., `DPDP Sec 8(7) + DoT License Condition`) and hold expiry (`DD/MM/YYYY`), confirming data cannot be auto-deleted prematurely. |
| 4 | *(Contrast Path)* Clicks **"Request Data Deletion"** on withdrawn optional *Reliance Retail Loyalty* (`consent_status = WITHDRAWN`, no legal hold). | `POST /api/consents/delete-request` -> `202 Accepted` -> Outbox sends `deletion.requested` HMAC webhook -> simulator transitions `PAUSED -> DELETED` -> ACK callback updates `deletion_status = SIMULATED_DELETED`. | UI shows `Simulated Deletion Confirmed` badge alongside explicit `no-fake-claims` notice: *"Simulator state updated to DELETED; this prototype cannot verify real-world company database deletion."* |

---

## UJ-05: AI Privacy Notice & Screenshot Scanning in Hindi & Marathi

* **Actor:** Ordinary Citizen (**Priya** or **Aarav**) evaluating a suspicious signup notice before agreeing.
* **Preconditions:** Authenticated citizen session; navigates to Screen 3 (`/scanner`).

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Opens `/scanner` and selects **`हिन्दी`** (`hi`) or **`मराठी`** (`mr`) in the Output Language Selector (`44x44px` buttons). | Sets `output_lang = "hi"` (or `"mr"`) in form state. | Selector `aria-pressed="true"` reflects choice; Devanagari font (`Noto Sans Devanagari`) prepares output typography. |
| 2 | Uploads `sample-telecom-signup-dark-pattern.png` (`<= 5 MB`) via `Choose File` button OR clicks **"Sample: Telecom Signup Dark Patterns"** preset (`sample_preset: telecom_signup_dark_patterns`) OR pastes policy text (`<= 30,000` chars). | Client checks MIME type (`PNG/JPG/WEBP/PDF`) and file size (`<= 5 MB`) before submission. | Selected filename/preset displays with clear `"Remove"` control. Pre-AI assurance strip confirms RAM-only processing & local PII scrubbing. |
| 3 | Clicks **"Analyze Notice"**. | `POST /api/notice/analyze` (`multipart/form-data` or JSON). Backend checks `GEMINI_TIER_MODE`/`AI_DPA_VERIFIED` privacy gate (blocking arbitrary user uploads with `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET` in synthetic-only mode unless `sample_preset` or verified paid/ZDR DPA is active), validates magic bytes, strips EXIF metadata in RAM, runs **fail-closed** regex + local OCR pixel scrubbing (`503 AI_PRIVACY_GUARD_UNAVAILABLE` if scrubber/OCR fails — never sends unmasked docs), calls `google-genai` (`gemini-2.5-flash`) with `<untrusted_notice_document>` delimiter & strict JSON schema, discards RAM buffer, saves non-PII findings to `notice_analyses` (`DRAFT_REVIEW_ONLY`). **Zero writes to `user_consents`.** | Accessible status banner announces `"Checking privacy guard & masking sensitive numbers locally -> Generating Hindi/Marathi screening report..."`. |
| 4 | Inspects structured results on Screen 3. | `200 OK` returns `NoticeAnalysisResponse` (`mutated_consents: false`). | Renders:<br>1. **Human Review Banner** (because `overall_risk_score > 0.70` or any finding `confidence < 0.70`): *"Screening aid only — not certified legal advice."*<br>2. **PII Guard Chip:** `"Local PII Guard: X sensitive identifiers masked before AI call."`<br>3. **Findings Cards:** Pre-Ticked Checkbox (`CRITICAL`), Bundled Consent (`HIGH`), Excessive PAN/GPS Collection (`HIGH`), each with **Confidence Bar**, **Direct Document Evidence Quote** strictly separated from **AI Model Interpretation** in Hindi/Marathi.<br>4. **Reviewable Draft Card (`DRAFT_REVIEW_ONLY`):** Read-only checklist confirming **zero active consents were modified**. |

---

## UJ-06: Cryptographic Receipt Verification & Verifiable JSON/PDF Export

* **Actor:** Ordinary Citizen (**Aarav**) auditing past consent actions and exporting proof.
* **Preconditions:** Withdrawal/deletion events exist from UJ-03 / UJ-04; navigates to Screen 4 (`/history`).

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Opens `/history`. | `GET /api/audit/history/{user_id}?page=1&limit=20` returns chronological events newest-first. | Displays **Proof Boundary Box** (*What this export proves vs. does not prove*) and timeline rows formatted in IST **`DD/MM/YYYY HH:mm:ss`**, covering `CONSENT_GRANTED`, `CONSENT_DENIED`, `WITHDRAWAL_*`, `SEC7A_NON_CONSENT_INDICATED`, full retrievable versioned notice link (`GET /api/notices/{notice_version_id}` + `notice_snapshot_hash`), non-PII `sharing_metadata`, `GRANTED -> WITHDRAWN`, `ACTIVE -> STOPPED`, `ACKNOWLEDGED`, and `SIM-REL-...`. |
| 2 | Expands `"View Technical Details"` on `#42` (`WITHDRAWAL_ACKNOWLEDGED`) and clicks `"Verify Receipt Integrity"`. | Opens Radix `Dialog` and calls `GET /api/audit/receipts/{receipt_id}/verify` (backed by `/api/audit/roots/{user_id}`). Backend recomputes canonical payload hash, verifies Ed25519 signature against `RECEIPT_ED25519_PUBLIC_KEY`, validates `prev_event_hash -> event_hash` SHA-256 chain, and verifies independent **`audit_hash_roots`** anchor signature (`anchor_verified: true`). | Verification Modal displays green **PASS** indicators (`Banyan Emerald #0D6E4F` + `CheckCircle2` icon): `signature_valid: true` (*Ed25519 Signature Valid*), `hash_chain_valid: true` (*SHA-256 Chain Intact*), `anchor_verified: true` (*Independent Root Anchor Intact*), `receipt_ref`, `verified_at` (`DD/MM/YYYY HH:mm:ss`), and `scope_notice`. |
| 3 | Closes modal (`Escape` returns focus) and clicks **"Download Signed JSON"** or **"Download Audit PDF"**. | `GET /api/audit/export/{user_id}?format=json` (or `format=pdf`). | Browser downloads `.json` (containing `export_metadata` proof boundary, `anchor_proof` signed `audit_hash_roots` checkpoint, `receipt_public_keys`, full retrievable `notices` map from `consent_notices`, `chain_integrity_verified`, `sharing_metadata`, and signed `events[]` aligned with Rule 4 First Schedule Part B Items 3 & 4(b)) or programmatic ReportLab `.pdf` with `"Simulated Demonstration Audit Record"` header. |

---

## UJ-07: Supporting DPO / Auditor Console — DLQ Retry & Hash-Chain Verification

* **Scope Note:** Executed in the **separate** `apps/admin-web` application (`http://localhost:3001`), strictly classified as **Supporting / Stretch Scope**.
* **Actor:** Compliance Auditor (`role = AUDITOR`) or System Admin (`role = ADMIN`).

| Step | User Action & UI Element | System / API / DB Operation | Visible Outcome & Accessibility |
|---|---|---|---|
| 1 | Logs into `admin-web` using operator credentials. | `POST /api/admin/auth/login` validates Argon2id password hash against `admin_operators` and issues `aether_admin_session` (`aud: "aether-admin"`). Citizens attempting `/api/admin/*` receive `403`. | Lands on `/` (`GET /api/admin/fiduciaries/health`) showing Reliance/BEST/Tata simulator uptime, p95 ACK latency, and DLQ counts. Zero raw PII shown anywhere. |
| 2 | Navigates to `/webhooks` (**Webhook Outbox & DLQ Retry Manager**). | `GET /api/admin/webhooks/deliveries` lists deliveries by `webhook_delivery_status` (`PENDING`, `RETRYING`, `ACKNOWLEDGED`, `FAILED_DLQ`). | Identifies a `FAILED_DLQ` delivery (`last_http_status: 503`, `attempt_count: 5`) tied to pseudonymous `correlation_id`. |
| 3 | Clicks **"Retry Delivery"** (`44x44px` button; hidden/disabled for `DPO_VIEWER`). `ADMIN` can also rotate/revoke directional webhook `kid`s on `/webhooks`. | `POST /api/admin/webhooks/{delivery_id}/retry` re-queues delivery preserving the exact original `Idempotency-Key` (`202 Accepted`); key lifecycle calls hit `/api/admin/webhooks/keys/rotate` or `/revoke`. | Outbox delivers safely using active outbound `kid`; simulator deduplicates via `Idempotency-Key` if previously processed or transitions once -> status updates to `ACKNOWLEDGED`. |
| 4 | Opens `/audit` (**Pseudonymous Hash-Chain Verifier**). | `GET /api/admin/audit/events` inspects per-user sequential `user_chain_seq`, `prev_event_hash -> event_hash`, and verifies continuity. | Confirms zero broken links, zero raw PII, and zero capability for any admin role to alter citizen `user_consents`. |

---

## UJ-08: Error Recovery Journeys

### UJ-08A: Simulator `503` Transient Outage & Outbox Retry / DLQ Recovery
1. **Fault Trigger:** An `ADMIN` operator enables `force_503 = true` for `best` via `apps/admin-web/demo-controls` (`PATCH /api/admin/simulator/best/faults`), or simulator temporarily restarts.
2. **Citizen Action:** Citizen withdraws an optional permission on BEST (`/fiduciaries/best`) -> `POST /api/consents/toggle` commits `WITHDRAWAL_REQUESTED` / `PAUSED` + `audit_events` + `webhook_deliveries (PENDING)` and returns `202 Accepted`.
3. **Failure & Honest UI Feedback:** Outbox calls `POST /mock/best/webhook/consent` -> receives `503 SIMULATED_TRANSIENT_FAILURE` -> moves delivery to `RETRYING` (`2s -> 8s -> 30s -> 120s -> 300s` with jitter). Screen 2 live stepper shows Ochre `RETRYING` status: *"Withdrawal recorded locally; waiting for BEST simulator recovery (automatic retry in progress)."* Citizen instruction is **never lost**.
4. **Recovery Outcomes:**
   * **Case A (Recovers within 5 retries):** Simulator comes back healthy -> Outbox sends same `Idempotency-Key` (with fresh `X-Webhook-Id` nonce) -> Simulator returns signed `200 OK` ACK exactly once without duplicate state transitions -> UI resolves to `WITHDRAWN` / `STOPPED` (`ACKNOWLEDGED`).
   * **Case B (Exhausts all 5 retries -> `FAILED_DLQ`):** `webhook_deliveries` transitions to `FAILED_DLQ`; Illustrative Privacy Exposure Index deterministically adds `+5` unresolved friction weight (`UNRESOLVED_WEBHOOK_DLQ`); Screen 4 shows `FAILED_DLQ` badge transparently; Auditor recovers later via UJ-07 without duplicate citizen action.

### UJ-08B: AI Scanner Fail-Closed Privacy Gates (`503`), Rate Limit (`429`) & Input Validation (`413` / `415`)
1. **Fail-Closed Privacy Gates (`503 AI_PRIVACY_GUARD_UNAVAILABLE` / `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`):** If `pii_scrubber`/local OCR fails (`OCR_PII_MASKING_ENABLED=false`) OR if running under unverified provider tier (`GEMINI_TIER_MODE=hackathon_synthetic_demo` / `AI_DPA_VERIFIED=false`) with custom files/text, `/api/notice/analyze` fails closed before any external Gemini call and guides the citizen to safe static `sample_preset` testing without storing or leaking raw documents.
2. **Client Pre-Validation (`413` / `415` Prevention):** Selecting a `> 5 MB` image or `.docx` file triggers immediate accessible inline error (`role="alert"`) on `/scanner` before upload, leaving previously entered notice text intact.
3. **Rate Limit (`429 RATE_LIMIT_EXCEEDED`):** Exceeding `10 requests / minute / user` on `POST /api/notice/analyze` displays an inline Ochre alert: *"Screening limit reached (10 scans/minute). Wait briefly and click Analyze Notice again — your text is preserved."*
4. **Gemini Unavailable (`503 AI_PROVIDER_UNAVAILABLE`):** Backend catches upstream timeout/error without leaking stack traces or API keys and returns safe `ErrorEnvelope`. Screen 3 displays `role="alert"` retry banner while keeping pasted text and chosen `output_lang` intact so the citizen can retry in 1 click without retyping.

### UJ-08C: Mid-Session Language Switch (`EN -> HI -> MR`)
1. **Context:** Citizen is halfway through Screen 2 (`/fiduciaries/reliance`) inspecting purposes or halfway through Screen 3 (`/scanner`) after pasting a privacy notice.
2. **Action:** Clicks **`मराठी`** (`mr`) in the persistent header language switcher (`44x44px`, `aria-pressed`).
3. **Execution:**
   * Frontend calls `PATCH /api/users/{user_id}/preferences` (`{ "preferred_lang": "mr" }`) and updates `localStorage` (`aether_lang_v1`) + `<html lang="mr">`.
   * UI chrome switches to Marathi immediately; Screen 2 refetches `GET /api/fiduciaries/reliance/consents?lang=mr` so 3-bullet summaries and `withdrawal_consequence` render in Marathi at `17px / 1.65` line-height.
   * **State Preservation:** Active company filters, open confirmation modal context (if open), or pasted text inside Screen 3 `<textarea>` are preserved with zero loss of user work.
