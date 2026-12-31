# Three-Minute Judge Demo Storyboard — AETHER '27

**Owner:** Technical Product Lead & `aether-architect`
**Date:** 31 December 2026
**Target Duration:** Exactly **3 minutes 00 seconds** (`0:00 – 3:00`)

> [!IMPORTANT]
> **Demo Truthfulness Mandate (`no-fake-claims`)**
> During the live pitch, presenters and UI labels must NEVER state or imply that AETHER '27 connects to real Reliance, BEST, or Tata servers, triggers real-world erasure, or holds DPBI registration. Presenters explicitly frame the three companies as **interoperable fiduciary simulators** proving the DPDP Rule 4 Consent Manager protocol.

---

## Pre-Demo Readiness Checklist (T-5 Minutes)
1. Run `POST /api/admin/demo/reset` (or reset script) to ensure seeded demo citizen **Aarav (`users.id`)** starts at exact **Illustrative Privacy Exposure Index: 28/100** (inverse of the team blueprint's `72/100` sample control figure; non-regulatory), with `Reliance`, `BEST`, and `Tata` simulators healthy (`fault_injection = off`).
2. Keep 3 browser tabs/windows clean:
   * Main tab: `http://localhost:3000` (`apps/citizen-web`, starting in English)
   * Side drawer or split tab (optional brief peek at `1:35`): `http://localhost:3001/webhooks` (`apps/admin-web` live webhook inspector)
   * Ready desktop sample file: `sample-telecom-signup-dark-pattern.png` (pre-ticked marketing checkbox + excessive PAN & background GPS prompt, synthetic non-PII form).

---

## Minute-by-Minute Architecture-Traced Script

### Segment 1 (`0:00 – 0:30`) — The Hook: Citizen Privacy Gap & Data-Blind Vision
* **UI Component:** Login / Landing Banner (`apps/citizen-web`) showing **"DPDP Act Consent Manager Prototype — Simulated Environment"** and **"Continue as Demo Citizen (Aarav)"**.
* **API Call:** `POST /api/auth/demo-login` (`{ "demo_profile": "aarav_demo", "preferred_lang": "en" }`).
* **Database Operation:** Read `users` via keyed `phone_hash` (`HMAC-SHA-256`), return pseudonymous `users.id` UUIDv4 in `HttpOnly` JWT cookie. Zero raw phone number stored or returned.
* **Simulator Operation:** None.
* **Observable Result:** Instant transition to Screen 1 (`/`) without raw phone/Aadhaar/PAN input.
* **Judge-Facing Narrative:**
  > *"Indian citizens click 'I Agree' across telecoms, retail apps, and utilities every day without knowing what optional tracking they enabled or how to revoke it. With DPDP Rule 4 opening Consent Manager registration in November 2026 and full fiduciary compliance arriving May 2027, citizens need 'UPI for Personal Data'. AETHER '27 is a data-blind prototype: notice we never store raw phone numbers, Aadhaar, or PAN—only pseudonymous UUIDs and consent artefacts."*

---

### Segment 2 (`0:30 – 1:15`) — Live Footprint: Dashboard, Exposure Index & Three Simulated Fiduciaries
* **UI Component:** **Screen 1 — My Data Footprint** (`PrivacyExposureIndexRing`, `FilterBar`, `FiduciaryCardGrid`).
* **API Call:** `GET /api/dashboard/{user_id}` (`200 OK`).
* **Database Operation:** Indexed read across `fiduciaries`, `consent_purposes`, `user_consents`, `webhook_deliveries`; computes deterministic Illustrative Privacy Exposure Index live (`4 * 3 [optional] + 8 * 2 [high-risk] = 28/100`, non-regulatory; lower = less exposure).
* **Simulator Operation:** Health status badge reflects active simulator registration.
* **Observable Result:** Index **28/100** (clearly marked non-regulatory) with expandable breakdown popover; 3 clearly labeled **Simulated** cards (**Reliance — Jio/Retail**, **BEST — Transit/Power**, **Tata — Neu/Power**); severity filter cleanly isolates High-Risk vs Legal Hold & `LEGITIMATE_USE` items.
* **Judge-Facing Narrative:**
  > *"Here is Aarav's Privacy Command Center. His Illustrative Privacy Exposure Index is 28 out of 100—an explainable non-regulatory indicator weighted across 3 enabled optional consents and 2 active high-risk flags, so lower always means lower exposure. We see three simulated ecosystems: Reliance, BEST, and Tata, clearly distinguishing legal-hold and non-consent processing bases from optional permissions."*

---

### Segment 3 (`1:15 – 2:00`) — One-Tap Revoke, Signed Webhook, Simulator ACK & Legal Hold Contrast
* **UI Component:** **Screen 2 — Company Detail View** (`/fiduciaries/reliance`): React Flow mini data-flow graph, categorized purposes (`Active (Required)` + `Legal Hold` [`LEGITIMATE_USE` / `SEC_7E_LEGAL_DUTY`, `ESSENTIAL_FOR_SERVICE`, `STATUTORY_RETENTION_HOLD`] on Jio Telecom KYC vs `Optional` [`CONSENT`, `OPTIONAL`] + `Risk Flag: HIGH` on Reliance Retail Loyalty Profiling), withdrawal confirmation modal, live webhook status indicator.
* **API Calls:**
  1. `GET /api/fiduciaries/reliance/consents` (`200 OK`).
  2. Citizen clicks **"Withdraw Consent & Stop Processing"** on *Reliance Retail Loyalty & Personalized Ads* -> confirms modal -> `POST /api/consents/toggle` (`action: "WITHDRAW"`, `Idempotency-Key: ...`) -> `202 Accepted`.
  3. (Quick contrast peek): Hover/click disabled toggle on *Jio Telecom KYC* showing `Legal Hold` (`DPDP Sec 8(7) + DoT License Retention`, `processing_basis: LEGITIMATE_USE / SEC_7E_LEGAL_DUTY`, `retention_constraint: STATUTORY_RETENTION_HOLD`) — explaining why withdrawal only affects consent-based processing, whereas BEST Sec 7(a) *Chalo/BEST Bus Pass* supports distinct `INDICATE_NON_CONSENT`, and deletion cannot override statutory holds.
* **Database Operation:**
  * Single ACID transaction: verify `processing_basis == 'CONSENT'`; `user_consents` -> `WITHDRAWAL_REQUESTED` / `PAUSED`; append hash-chained `audit_events` (`WITHDRAWAL_REQUESTED`, `notice_version_id` -> immutable `consent_notices`, `notice_snapshot_hash`); insert `webhook_deliveries` outbox (`PENDING`).
  * Outbox dispatches -> Simulator ACKs -> ACID update: `user_consents` -> `WITHDRAWN` / `STOPPED` / `ELIGIBLE`; append `WITHDRAWAL_ACKNOWLEDGED` & `PROCESSING_STOPPED` to `audit_events`; issue Ed25519 `consent_receipts` and anchor checkpoint in `audit_hash_roots`.
* **Simulator Operation:** `POST /mock/reliance/webhook/consent` verifies outbound `kid` `X-Webhook-Signature` (`HMAC-SHA-256`), validates timestamp ±300s & nonce, transitions virtual record `ACTIVE -> PAUSED`, returns `SIM-REL-...`, and triggers `POST /api/webhooks/fiduciary-ack` signed with its separate inbound `kid` key.
* **Observable Result:** Purpose displays 5 distinct states (`Withdrawn` · `Processing Stopped` · `Eligible` · `7-Yr Audit` · `Acknowledged`), React Flow edge animates/turns halted, ACK receipt ID `SIM-REL-...` appears, and Privacy Exposure Index drops live from **28 -> 16/100**!
* **Judge-Facing Narrative:**
  > *"Inside Reliance's simulator, notice the data flow separates statutory Telecom KYC—explicitly marked Legal Hold—from consent-based Retail Ad Profiling. With one tap, Aarav withdraws marketing consent. Notice our wording and state model: withdrawal stops consent-based processing without claiming instant deletion of statutory telecom records. Behind the scenes, our outbox dispatches a directional HMAC-SHA-256 webhook with a key identifier, replay protection, and idempotency key to Reliance's simulator, verifies a distinct inbound ACK signature, and drops Aarav's exposure index live from 28 to 16."*

---

### Segment 4 (`2:00 – 2:40`) — Multilingual AI Notice & Screenshot Scanner (Synthetic Fail-Closed Mode)
* **UI Component:** **Screen 3 — AI Notice & Screenshot Scanner** (`/scanner`), language selector (`हिन्दी` or `मराठी`), curated synthetic sample preset (`telecom_signup_dark_patterns`) or synthetic demo form (`sample-telecom-signup-dark-pattern.png` when `AI_DPA_VERIFIED=true`).
* **API Call:** `POST /api/notice/analyze` (`sample_preset=telecom_signup_dark_patterns` or synthetic demo multipart + `output_lang=hi`).
* **Database Operation:** Privacy gate validates `GEMINI_TIER_MODE`/`AI_DPA_VERIFIED` (failing closed `503` on personal/unverified uploads); transient buffers stay strictly in RAM (`BytesIO`), EXIF stripped, fail-closed regex + local OCR scrubber runs; only sanitized findings stored in `notice_analyses` (`DRAFT_REVIEW_ONLY`). **Zero writes to `user_consents`.**
* **Simulator Operation:** None.
* **Observable Result:** Within ~3–5 seconds, Screen 3 renders:
  * Fail-closed Privacy Guard & Redacted PII confirmation (`0` leaked IDs),
  * Evidence Quotes separated from AI Interpretation,
  * **Pre-Ticked Marketing Checkbox** (`CRITICAL`, confidence `0.94`), **Bundled Consent** (`HIGH`), **Excessive Data Collection (PAN + Background GPS for Loyalty)** (`HIGH`),
  * Plain-language explanation in **Hindi** (or **Marathi**),
  * Human-review advisory banner (`overall_risk_score > 0.70`) and non-mutating Reviewable Draft Card.
* **Judge-Facing Narrative:**
  > *"Before agreeing to a new service, citizens can inspect a signup notice or preset. Our privacy gate fails closed—without a verified zero-retention provider contract or working local OCR masking, real user uploads are blocked so personal data never leaves unmasked. Once cleared on synthetic notices, our backend isolates untrusted text against prompt injection and outputs verbatim evidence quotes alongside plain-language Hindi or Marathi guidance without modifying real consents."*

---

### Segment 5 (`2:40 – 3:00`) — Audit Ledger, Independent Hash-Root Verification & Close
* **UI Component:** **Screen 4 — Consent History & Export** (`/history`) showing chronological timeline (consents given/denied/withdrawn, notice snapshot hash, sharing metadata), **"Verify Receipt Integrity"** badge, **"Download Signed JSON"** & **"Download Audit PDF"** buttons.
* **API Calls:**
  1. `GET /api/audit/history/{user_id}` (`200 OK`).
  2. Click **Verify Integrity** -> `GET /api/audit/receipts/{receipt_id}/verify` (`200 OK`: `signature_valid: true, hash_chain_valid: true, anchor_verified: true`).
  3. Click **Download JSON** -> `GET /api/audit/export/{user_id}?format=json` (`200 OK`).
* **Database Operation:** Reads immutable `audit_events` + `consent_receipts` + `audit_hash_roots`, walks `prev_event_hash -> event_hash` SHA-256 chain, validates Ed25519 receipt and independent root-anchor signatures.
* **Simulator Operation:** Displays `simulator_tx_ref` (`SIM-REL-...`) captured from Segment 3 ACK.
* **Observable Result:** Green **"Cryptographic Integrity Verified (Ed25519 + SHA-256 Chain + Independent Root Anchor Intact)"** badge + downloaded machine-readable JSON file containing `anchor_proof`, Rule 4 notice/sharing/denial fields, and explicit *"What this export proves vs. does not prove"* notice.
* **Judge-Facing Narrative:**
  > *"Finally, every state transition is chained with SHA-256 hashes and backed by an Ed25519 signed receipt. Citizens can export machine-readable JSON or PDF records aligned with Rule 4's seven-year artefact log—and verify cryptographic integrity in one click, with complete honesty about what a simulated receipt proves. AETHER '27 makes personal data control as transparent and trustworthy as UPI."*
