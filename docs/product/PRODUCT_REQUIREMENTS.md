# Product Requirements Document (PRD) — AETHER '27

**Product Name:** AETHER '27 — Citizen-First DPDP Consent Manager ("UPI for Personal Data")
**Version:** Phase 2 Specification (v2.0)
**Date:** 31 December 2026
**Author:** Technical Product Lead & `aether-architect`

> [!IMPORTANT]
> **Blueprint Source Traceability Notice (Verified)**
> The original 12-page source PDF ([Citizen-First DPDP Consent Manager — Team Blueprint (Aether' 27).pdf](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/blueprint/Citizen-First%20DPDP%20Consent%20Manager%20%E2%80%94%20Team%20Blueprint%20(Aether'%2027).pdf)) has been copied into `docs/blueprint/` and inspected across all 12 pages. Screen 1–4 journeys, the 5 core tables, 6 core API routes, 3 simulated fiduciaries (Reliance, BEST, Tata), 25-day build window, and 3-minute demo flow match the blueprint while hardening regulatory accuracy (e.g. non-regulatory `Privacy Exposure Index`, orthogonal `processing_basis`/`service_criticality`/`retention_constraint`, Section 7(a) `INDICATE_NON_CONSENT`, and honest simulator/withdrawal semantics).

> [!NOTE]
> **Prototype Boundary Disclosure**
> AETHER '27 is a **functional hackathon prototype and reference architecture**, NOT a registered Consent Manager under Rule 4 of the DPDP Rules, 2025. All connected companies (**Reliance — Jio/Retail**, **BEST — Transit/Power**, **Tata — Neu/Power**) are **software simulators** operated solely for demonstration.

---

## 1. Product Vision & Problem Statement

### Vision
A single, data-blind consumer platform where Indian citizens can see where their personal data is processed across connected enterprises, understand consent notices in **English, Hindi, or Marathi**, manage optional permissions with one tap, and initiate verifiable consent withdrawal and audit exports through interoperable webhook integrations — bringing **"UPI-like simplicity"** to personal data control.

### Core Citizen Pain Points Addressed
1. **Fragmented, invisible consent:** Citizens forget which services hold marketing, profiling, or location permissions across telecom, retail, transit, and utility providers.
2. **Dark patterns in notices:** Pre-ticked checkboxes, bundled mandatory+optional clauses, and dense English legalese prevent informed consent under DPDP Act Sections 5 & 6.
3. **Asymmetric withdrawal:** Granting takes one tap; withdrawing requires hunting through obscure menus, and citizens cannot verify whether a company acknowledged stopping processing.
4. **Confusion between withdrawal and deletion:** Citizens assume revoking consent instantly deletes billing or statutory KYC records, creating mistrust when legally retained records persist.

---

## 2. Target Personas & Application Boundaries

| Persona | Application | Scope Classification | Primary Needs |
|---|---|---|---|
| **Ordinary Indian Citizen** (Priya / Aarav — multilingual mobile & desktop user) | `apps/citizen-web` | **Core MVP (4 Screens)** | Plain-language footprint overview, one-tap optional consent withdrawal, dark-pattern notice scanning in EN/HI/MR, verifiable consent history & export. |
| **DPO / Compliance Auditor** (Supporting Ops Persona) | `apps/admin-web` | **Supporting / Stretch Scope** | Monitor simulator webhook health, inspect hash-chained audit logs, verify cryptographic receipts, trigger DLQ retries, reset seeded demo state (zero raw PII, cannot modify citizen consents). |
| **Hackathon Judge / Evaluator** | `apps/citizen-web` (+ optional `admin-web` telemetry view) | **3-Minute Live Demo Target** | Clear 3-minute narrative proving data-blindness, live signed webhook dispatch + ACK, multilingual Gemini notice analysis, legal-hold distinction, and tamper-evident receipt verification. |

---

## 3. Core MVP Scope: Four Citizen-Facing Screens

Per `blueprint-first` and `separate-apps` rules, the citizen MVP consists strictly of **four** screens:

### Screen 1 — My Data Footprint (`/`)
* **Purpose:** Citizen's privacy command center.
* **Required Elements:**
  * Persistent **Prototype & Simulator Disclosure Banner** ("Simulated DPDP Prototype — Not a Registered Consent Manager; Reliance, BEST & Tata integrations are local simulators").
  * **Illustrative Privacy Exposure Index** (`0–100`, non-regulatory) calculated deterministically via documented backend formula (see Section 5), showing interactive breakdown tooltip ("Why is my exposure index 28/100?") and explicitly stating that lower values reflect reduced optional/risk-flagged exposure rather than statutory compliance certification.
  * **Summary Metrics Bar:** Total connected simulated fiduciaries (`3`), active optional consents enabled, active risk flags, active legal holds (with orthogonal `processing_basis`, `service_criticality`, and `retention_constraint` separated cleanly).
  * **Three Simulated Fiduciary Cards:**
    1. **Reliance** (*Jio / Retail Ecosystem*)
    2. **BEST** (*Transit / Power Ecosystem*)
    3. **Tata** (*Neu / Power Ecosystem*)
  * **Filters:** Filter by Company (`All`, `Reliance`, `BEST`, `Tata`) and Risk Severity (`All`, `Critical/High`, `Medium`, `Low`, `Legal Hold`).
  * **Visual Distinction:** Text + icon + accessible color badges clearly separating **Required** vs **Optional** vs **Legal Hold** vs **Risk Flag** processing (never color-only), alongside explicit **`processing_basis`** labels.

### Screen 2 — Company Detail View (`/fiduciaries/[fid]`)
* **Purpose:** Inspect processing purposes and manage consent for one fiduciary.
* **Required Elements:**
  * **Company Identity & Simulated Integration Status Badge** (e.g., `Simulated Webhook Online`, last ACK timestamp, fiduciary DPDP posture score).
  * **Mini Interactive Data-Flow Visualization** (`@xyflow/react` / React Flow): Citizen Consent Manager → Purpose Category → Processing Status (`ACTIVE` / `PAUSED` / `STOPPED`) → Retention/Simulator State (`ACTIVE` / `PAUSED` / `DELETED` / `LEGAL_HOLD`), with keyboard-accessible node inspection and text fallback list for screen readers.
  * **Purpose & Permission Cards** categorized explicitly into:
    * `Active (Required)` — service-essential purposes (`service_criticality = ESSENTIAL_FOR_SERVICE`) grounded in DPDP Sec 7 `LEGITIMATE_USE` (`SEC_7E_LEGAL_DUTY` for statutory telecom/electricity obligations, which reject unilateral toggle with `422 NON_DISCRETIONARY_STATUTORY_GROUND`, OR `SEC_7A_VOLUNTARY` for voluntary pass provision where the citizen CAN express non-consent via `INDICATE_NON_CONSENT` / `REQUEST_CESSATION` with documented pass-suspension consequence).
    * `Optional` — strictly `processing_basis = 'CONSENT'`, `service_criticality = OPTIONAL`, toggleable (`Grant Consent` / `Deny Consent` / `Withdraw Consent`) with one-tap parity (DPDP Sec 6(4)). Withdrawal affects **only** processing grounded in that specific consent.
    * `Legal Hold` — post-collection retention constraint (`retention_constraint = STATUTORY_RETENTION_HOLD`) showing exact record category, legal basis, retention expiry date, and why erasure cannot bypass law (DPDP Sec 8(7) — NEVER treated as a general processing basis).
    * `Risk Flag` — highlighted risky practices (e.g., cross-app profiling, precise background GPS).
  * **Three-Bullet Plain-Language Summary** per purpose, localized in **English, Hindi, and Marathi**.
  * **Explicit Action Semantics & Separate Lifecycle States:** Five distinct states are tracked independently (Consent Status, Processing Status, Deletion Request Status, Data Retention Status, and Webhook Delivery Status). Withdrawal button clearly reads **"Withdraw Consent & Stop Processing"** (and shows a notice: *"This instructs the simulated fiduciary to pause/stop processing for this purpose. It does NOT immediately erase records subject to legal retention."*). Separate **"Request Data Deletion"** action handles withdrawn eligible records (`WITHDRAWN` -> `DELETION_REQUESTED` -> `SIMULATED_DELETED` vs `BLOCKED_BY_LEGAL_HOLD`).
  * **Live Webhook Dispatch & ACK Indicator** when withdrawal completes (`Dispatched -> Verifying Inbound Kid Signature -> Acknowledged`).

### Screen 3 — AI Notice & Screenshot Scanner (`/scanner`)
* **Purpose:** Decode dense or manipulative privacy notices for ordinary citizens.
* **Required Inputs:**
  * File upload (`PNG`, `JPG`, `WEBP`, `PDF`, max 5 MB) of registration screens/privacy notices, OR
  * Pasted privacy policy / terms text (max 30,000 characters), plus one-click **Seeded Demo Sample Notice** (e.g., "Sample Telecom/Retail Signup Screen with Pre-Ticked Marketing & Excessive PAN/GPS").
  * Output explanation language selector: **English / Hindi / Marathi** (auto-respects user's preferred language, toggleable per scan).
* **Required AI Capabilities:**
  * Extract collected data categories and declared purposes.
  * Classify mandatory vs. optional fields.
  * Detect **pre-selected (pre-ticked) consent checkboxes**.
  * Detect **bundled consent patterns** (tying marketing/data sharing to core signup).
  * Detect **potentially excessive data collection** (e.g., demanding PAN, Aadhaar, or contacts for a transit pass or shopping newsletter).
  * Flag confusing/ambiguous wording or missing withdrawal/DPO contact info.
* **Required Output Contract:**
  * **Direct Document Evidence** (exact quoted text or visual region description) explicitly separated from **AI Model Interpretation**.
  * **Risk Classifications** (`CRITICAL | HIGH | MEDIUM | LOW`) and per-finding **Confidence Score** (`0.00–1.00`).
  * **Human Review Banner** automatically triggered when `confidence < 0.70` or `overall_risk_score > 0.70` ("Screening aid only — not certified legal advice").
  * **Plain-Language Citizen Explanation** in selected language (EN/HI/MR).
  * **Reviewable Draft Card:** Summarizes recommended citizen actions (e.g., "Uncheck optional promo box before proceeding"); **strictly read-only/advisory** — NEVER silently alters `user_consents`.
  * **Fail-Closed Privacy Guardrails:** External Gemini calls **never** receive original personal documents if PII regex scrubbing or local OCR pixel masking fails (`503 AI_PRIVACY_GUARD_UNAVAILABLE`). In free-tier / unverified DPA modes (`GEMINI_TIER_MODE=hackathon_synthetic_demo` or `AI_DPA_VERIFIED!=true`), arbitrary user uploads/text fail closed (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`), permitting synthetic-only curated presets (`sample_preset`).

### Screen 4 — Consent History & Export (`/history`)
* **Purpose:** Auditable chronological ledger of consent instructions, fiduciary notices, sharing events, webhook proofs, anchored checkpoints, and machine-readable exports.
* **Required Elements:**
  * **Chronological Event Timeline** (newest first, filterable by fiduciary, action type, webhook status), covering Rule 4 First Schedule Part B Item 3 seven-year artefact categories: consents given, denied (`CONSENT_DENIED`), withdrawn, or Sec 7(a) non-consent indicated (`SEC7A_NON_CONSENT_INDICATED`); full retrievable versioned notice records (`consent_notices` via `notice_version_id` + `notice_snapshot_hash`); and non-PII transferee sharing references (`sharing_metadata`).
  * **State-Transition Details:** Before/after `consent_status`, `processing_status`, `deletion_status`, `retention_status`, `processing_basis`, `correlation_id`, and timestamp (IST `DD/MM/YYYY HH:mm:ss`).
  * **Webhook Dispatch & ACK Status:** Live status badges (`PENDING`, `DISPATCHED`, `RETRYING`, `ACKNOWLEDGED`, `FAILED_DLQ`) with expandable signed ACK receipt reference, `kid`, and transaction ID.
  * **Downloadable Exports:**
    * **Machine-Readable JSON** (Rule 4 First Schedule Part B Item 4(b) alignment) signed with Ed25519 receipt signature, per-user SHA-256 hash-chain proofs, and independent `audit_hash_roots` anchor proof.
    * **Human-Readable PDF** summary report with explicit disclaimer banner ("Simulated Demonstration Audit Record").
  * **Interactive Integrity Verification:** **"Verify Receipt Integrity"** button invoking `GET /api/audit/receipts/{receipt_id}/verify` (and `GET /api/audit/verify-chain/{user_id}` / `GET /api/audit/roots/{user_id}`) showing hash-chain continuity (`PASS` / `TAMPERED`), Ed25519 signature validation, and independent **`audit_hash_roots`** anchor verification.
  * **Explicit Scope Disclosure:** Clearly states what the export **proves** (recorded user instruction, notice snapshot hash, uncorrupted hash chain bound to an independent signed root anchor, simulated ACK signature) vs. **does not prove** (real-world company database deletion or DPBI statutory certification).

---

## 4. Supporting / Stretch Scope: Admin & Auditor Console (`apps/admin-web`)

* **Classification:** Supporting operational & demonstration console (**NOT** one of the four citizen MVP screens).
* **Isolation:** Separate Next.js deployment, separate RBAC login (`ADMIN`, `AUDITOR`, `DPO_VIEWER`), namespace `/api/admin/*`.
* **Capabilities:**
  * Simulated fiduciary health & latency view (`Reliance`, `BEST`, `Tata`).
  * Webhook delivery monitor & Dead-Letter Queue (`FAILED_DLQ`) manual retry trigger.
  * Fault-injection control panel for simulator QA/demo testing (e.g., toggle transient `503` on BEST simulator to demonstrate retry + idempotency!).
  * Read-only consent event & hash-chain integrity inspector (no raw PII; pseudonymous `user_id` only).
  * Demo Reset / Seed Data button (protected to `ADMIN` role only, disabled in production mode).
* **Hard Restriction:** Admin console **cannot** grant or withdraw consent on behalf of a citizen and **never** displays raw phone numbers, Aadhaar, PAN, or bank details.

---

## 5. Deterministic Illustrative Privacy Exposure Index Specification (Non-Regulatory)

| Factor | Condition | Weight Impact | Rationale |
|---|---|---|---|
| **Baseline Exposure** | Citizen profile initialized | **0** | Minimum exposure when zero optional or risky consents are active |
| **Enabled Optional Consents** | `processing_basis = 'CONSENT'` (`is_mandatory = false`) AND `consent_status = 'GRANTED'` | **+4 per purpose** | Each active optional processing channel increases personal data exposure surface |
| **Active Risk-Flagged Purposes** | `risk_severity IN ('HIGH', 'CRITICAL')` AND `processing_status IN ('ACTIVE', 'PAUSED')` | **+8 per purpose** | Excessive/profiling/cross-sharing risk currently active |
| **Active Medium-Risk Purposes** | `risk_severity = 'MEDIUM'` AND `processing_status IN ('ACTIVE', 'PAUSED')` | **+4 per purpose** | Moderate telemetry/personalization risk currently active |
| **Unresolved Withdrawal Friction** | `webhook_delivery_status = 'FAILED_DLQ'` OR stuck `WITHDRAWAL_REQUESTED` > 60s | **+5 per purpose** | Pending fiduciary cessation increases exposure duration |
| **Mandatory / Legitimate Use / Legal Hold Records** | `service_criticality = 'ESSENTIAL_FOR_SERVICE'` OR `processing_basis = 'LEGITIMATE_USE'` OR `retention_constraint = 'STATUTORY_RETENTION_HOLD'` | **0** | Non-discretionary service/Sec 7/statutory retention obligations do not add optional-consent exposure points |

* **Bounded Formula (`[0, 100]`, `direction: LOWER_IS_LESS_EXPOSURE`, `is_regulatory_metric: false`):**
  * `privacy_exposure_index = max(0, min(100, 4 * N_optional_active + 8 * N_high_risk_active + 4 * N_med_risk_active + 5 * N_dlq))`
  * Explicitly an **illustrative UX indicator only** — NOT a DPDP Act/Rules statutory compliance grade or regulatory certification.
* **Seeded Demo State Verification (`28/100` -> `16/100`, Blueprint Inverse Relationship):**
  * Seeded dataset starts with **3 enabled optional consents** (`3 × +4 = +12`), including **2 active high-risk optional purposes** (`2 × +8 = +16`; e.g., Reliance Retail Loyalty & Personalized Offers, Tata Neu Cross-Brand Behavioral Profiling), `0` failed webhooks: `12 + 16 = 28/100` exposure (equivalent to `100 - 28 = 72/100` on the team blueprint's inverse sample control scale).
  * When the citizen withdraws Reliance Retail Loyalty during the 3-minute demo (`consent_status -> WITHDRAWN`, `processing_status -> STOPPED`), `+4` optional and `+8` high-risk weights clear, lowering the index live on screen to **`16/100`** (`-12` exposure drop; inverse `100 - 16 = 84/100`).

---

## 6. Seeded Demonstration Ecosystem (Simulated Organizations Only)

| Fiduciary (Simulator) | Sector | Seeded Purposes (Illustrative Demo Data & Orthogonal Classifications) |
|---|---|---|
| **Reliance** (*Jio / Retail Simulator*) | Telecom & Retail | 1. **Jio Telecom Service & KYC Compliance** (`Active (Required)` + `Legal Hold`, `processing_basis: LEGITIMATE_USE` [`SEC_7E_LEGAL_DUTY` DoT/TRAI], `service_criticality: ESSENTIAL_FOR_SERVICE`, `retention_constraint: STATUTORY_RETENTION_HOLD`)<br>2. **Reliance Retail Loyalty & Personalized Offers** (`Optional`, `processing_basis: CONSENT`, `service_criticality: OPTIONAL`, `Risk Flag: HIGH` — **target of 1-tap demo revoke**)<br>3. **Partner Brand SMS Promotions** (`Optional`, `processing_basis: CONSENT`, `service_criticality: OPTIONAL`, `Risk Flag: HIGH` — seeded `WITHDRAWN`, third-party sharing) |
| **BEST** (*Transit / Power Simulator*) | Public Transit & Electricity | 1. **Electricity Metering & Statutory Billing** (`Active (Required)` + `Legal Hold`, `processing_basis: LEGITIMATE_USE` [`SEC_7E_LEGAL_DUTY` Electricity Act], `service_criticality: ESSENTIAL_FOR_SERVICE`, `retention_constraint: STATUTORY_RETENTION_HOLD`)<br>2. **Chalo/BEST Bus Commute Pass Validation** (`Active (Required)`, `processing_basis: LEGITIMATE_USE` [`SEC_7A_VOLUNTARY`], `service_criticality: ESSENTIAL_FOR_SERVICE`, `retention_constraint: NONE_BEYOND_RULE4_AUDIT` — supports distinct `INDICATE_NON_CONSENT` Sec 7(a) cessation request with documented pass pause consequence)<br>3. **Frequent Route Analytics & Crowd Alerts** (`Optional`, `processing_basis: CONSENT`, `service_criticality: OPTIONAL`, `Risk Flag: MEDIUM` — seeded `NOT_GRANTED`) |
| **Tata** (*Neu / Power Simulator*) | Super-App & Power Utility | 1. **Tata Power Utility Billing & Outage Alerts** (`Active (Required)` + `Legal Hold`, `processing_basis: LEGITIMATE_USE` [`SEC_7E_LEGAL_DUTY`], `service_criticality: ESSENTIAL_FOR_SERVICE`, `retention_constraint: STATUTORY_RETENTION_HOLD`)<br>2. **Tata Neu Cross-Brand Behavioral Profiling** (`Optional`, `processing_basis: CONSENT`, `service_criticality: OPTIONAL`, `Risk Flag: HIGH` — seeded `GRANTED`)<br>3. **Product Feedback Surveys** (`Optional`, `processing_basis: CONSENT`, `service_criticality: OPTIONAL`, `LOW` risk — seeded `GRANTED`) |

---

## 7. Non-Functional Requirements

| Category | Target Requirement |
|---|---|
| **Data-Blindness** | Zero persistent storage of raw phone, Aadhaar, PAN, bank account, or raw GPS anywhere in DB, logs, traces, errors, exports, or Gemini payloads. |
| **API Performance** | Dashboard & detail reads `< 300ms` p95 (excluding external Gemini call); Consent toggle local commit + response `< 400ms` p95; AI scanner `< 8s` p95. |
| **Accessibility** | **WCAG 2.2 Level AA** compliance across all 4 citizen screens and 3 languages (`axe-core` zero critical/serious violations; 4.5:1 contrast; keyboard navigation; 24x24px min targets, 44x44px preferred). |
| **Localization** | Seamless instant switching between `en`, `hi` (Devanagari), and `mr` (Devanagari) with Indian date (`DD/MM/YYYY`) and number formatting (`Noto Sans` + `Noto Sans Devanagari`). |
| **Reliability & Idempotency** | Zero duplicate consent/audit transitions under network retries or out-of-order simulator callbacks; dead-letter recovery supported. |
| **Honest Framing** | Every fiduciary badge, audit PDF/JSON export, and AI analysis card displays explicit prototype/simulation disclaimers. |
