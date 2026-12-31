# Screen Specifications & Visual Design System — AETHER '27

**Document Owner:** Frontend Engineer & Accessibility Specialist  
**Phase:** Phase 2 Detailed Product & UX Specification  
**Date:** 31 December 2026  
**Status:** Authoritative Frontend Specification (Zero Application Code — Blueprint & Contract Aligned)  
**Aligned Sources:** [PRODUCT_REQUIREMENTS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/PRODUCT_REQUIREMENTS.md) · [DECISION_LOG.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/DECISION_LOG.md) · [API_CONTRACTS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/API_CONTRACTS.md) · [openapi.yaml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/openapi.yaml) · [DPDP_LEGAL_RESEARCH.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/research/DPDP_LEGAL_RESEARCH.md)

> [!IMPORTANT]
> **Scope & Honesty Boundaries (`blueprint-first`, `separate-apps`, `no-fake-claims`, `no-secrets-frontend`)**
> 1. `apps/citizen-web` contains **strictly four citizen MVP screens**: `/` (My Data Footprint), `/fiduciaries/[fid]` (Company Detail View), `/scanner` (AI Notice & Screenshot Scanner), and `/history` (Consent History & Export).
> 2. `apps/admin-web` is a **physically separate Next.js application** classified as **Supporting / Stretch Scope** — never a 5th citizen screen.
> 3. Every citizen screen displays the non-dismissible **Prototype & Simulator Disclosure Banner**: AETHER '27 is NOT a registered Consent Manager under Rule 4 of DPDP Rules 2025, and Reliance, BEST, and Tata integrations are local software simulators only.
> 4. Frontend code holds **zero secrets** (`GEMINI_API_KEY`, HMAC secrets, Ed25519 private keys, and DB credentials remain exclusively in backend services) and never persists raw phone numbers, Aadhaar, PAN, bank accounts, or GPS coordinates.

---

## 1. Visual Design Token System

### 1.1 Aesthetic Direction: Civic Digital Infrastructure ("UPI for Personal Data")
AETHER '27 draws from modern Indian public digital infrastructure (UPI, DigiLocker, Account Aggregator): **calm civic authority, ledger-grade clarity, high-daylight legibility, and unmistakable state semantics**.

**Intentional Design Choices vs. Generic Defaults Avoided:**
* **Architectural ledger structure over SaaS card-clutter:** Surfaces use crisp `1px` hairline structural rules (`#CBD5E1`) and tonal surface shifts (`#F7F8FA` canvas vs. `#FFFFFF` active ledger panels) rather than soft blurred drop-shadows (`rgba(0,0,0,0.1)`), neon dark modes, or gradient washes.
* **Restrained focal hierarchy:** Each screen concentrates visual boldness in **one primary anchor** (Screen 1: deterministic score ring; Screen 2: purpose state & data-flow boundary; Screen 3: separated evidence vs. AI interpretation; Screen 4: chronological verifiable timeline).
* **Zero generic AI chrome:** No all-caps tracked eyebrow pills above every heading, no decorative middle-dot chains (`A · B · C`), no `→` arrows appended to every button, and no monospace font on ordinary UI labels (monospace is strictly reserved for cryptographic hashes, `receipt_ref`, and `simulator_tx_ref`).
* **Plain, active-voice citizen copy:** Actions name exact legal/system consequences (e.g., `"Withdraw Consent & Stop Processing"` rather than vague `"Disable"` or `"Submit"`).

---

### 1.2 Core Color Palette (6 Named Hex Tokens + Contrast Verification)

All foreground/background pairings have been verified against **WCAG 2.2 Level AA** (`>= 4.5:1` for normal text, `>= 3.0:1` for large text, focus rings, and UI component boundaries).

| Token Name | Hex Value | Semantic Role | Verified Contrast Ratios |
|---|---|---|---|
| **Civic Slate Ink** | `#142033` | Primary headings, body copy, score figure, ledger rows | `16.35:1` on `#FFFFFF` · `15.39:1` on `#F7F8FA` · `14.41:1` on `#EDF1F5` |
| **Limestone Canvas** | `#F7F8FA` | Global page background (reduces glare while preserving clean separation from `#FFFFFF` panels) | Paired with `#142033` (`15.39:1`) and `#475569` (`7.13:1`) |
| **Ashoka Indigo** | `#1B439B` | Primary actions, active navigation state, focus outlines, informational links | `9.04:1` on `#FFFFFF` · `8.51:1` on `#F7F8FA` · `#FFFFFF` text on `#1B439B` = `9.04:1` |
| **Banyan Emerald** | `#0D6E4F` | Verified receipt integrity (`PASS`), acknowledged webhook (`ACKNOWLEDGED`), stopped/withdrawn status | `6.25:1` on `#FFFFFF` · `5.88:1` on `#F7F8FA` · `#FFFFFF` text on `#0D6E4F` = `6.25:1` |
| **Marigold Ochre** | `#9A4D00` | Legal Hold badges, statutory retention notices, human-review advisories, `RETRYING` state | `6.11:1` on `#FFFFFF` · `5.75:1` on `#F7F8FA` · `#FFFFFF` text on `#9A4D00` = `6.11:1` |
| **Vermilion Signal** | `#B42318` | `HIGH`/`CRITICAL` risk flags, dark-pattern warnings, `FAILED_DLQ`, withdrawal confirm CTA | `6.57:1` on `#FFFFFF` · `6.19:1` on `#F7F8FA` · `#FFFFFF` text on `#B42318` = `6.57:1` |

**Supporting Neutral & Semantic Surface Tokens (Derived from Core Palette):**
* **Pure Surface (`#FFFFFF`):** Elevated cards, modals, timeline rows, input backgrounds.
* **Ledger Mist (`#EDF1F5`):** Prototype disclosure banner background, table headers, secondary pill containers (`#142033` text = `14.41:1`; `#475569` text = `6.68:1`).
* **Secondary Slate (`#475569`):** Supporting descriptions, timestamps, axis captions (`7.58:1` on `#FFFFFF`, `7.13:1` on `#F7F8FA`).
* **Control Border (`#64748B`) & Structural Hairline (`#CBD5E1`):** Interactive inputs/checkboxes use `#64748B` (`4.76:1` against `#FFFFFF`, exceeding WCAG 1.4.11 `3:1` UI contrast); static card dividers use `#CBD5E1`.
* **Semantic Tinted Badges (Always paired with matching dark semantic text + icon, never color alone):**
  * Indigo Tint `#EFF4FF` + `#1B439B` text (`8.20:1`) — `Active (Required)` / `Optional` info
  * Emerald Tint `#ECFDF5` + `#0D6E4F` text (`5.93:1`) — `Verified` / `Withdrawn (Stopped)`
  * Ochre Tint `#FFF7ED` + `#9A4D00` text (`5.76:1`) — `Legal Hold` / `Review Recommended`
  * Crimson Tint `#FEF2F2` + `#B42318` text (`6.01:1`) — `Risk Flag` / `DLQ Error`

---

### 1.3 Typography Scale (`Noto Sans` + `Noto Sans Devanagari`)

Loaded via `next/font/google` (`Noto_Sans` for Latin and `Noto_Sans_Devanagari` for Hindi & Marathi) with `display: "swap"` and CSS font stack:
```css
font-family: var(--font-noto-sans), var(--font-noto-devanagari), system-ui, -apple-system, sans-serif;
```

| Role | English (`en`) Size / Line Height | Hindi (`hi`) & Marathi (`mr`) Adjustment | Weight | Max Measure / Rules |
|---|---|---|---|---|
| **Display Score** | `36px` (`2.25rem`) / `1.15` | `36px` / `1.25` | `700` | `font-variant-numeric: tabular-nums` |
| **Page Heading (`h1`)** | `26px` (`1.625rem`) / `1.25` (`30px` desktop) | `27px` (`1.6875rem`) / `1.4` | `700` | Left-aligned; `letter-spacing: -0.01em` in EN only (`0` in HI/MR) |
| **Section Heading (`h2`)** | `20px` (`1.25rem`) / `1.35` | `21px` (`1.3125rem`) / `1.5` | `600` | Sentence case; no all-caps |
| **Card Title (`h3`)** | `17px` (`1.0625rem`) / `1.4` | `18px` (`1.125rem`) / `1.55` | `600` | Wraps cleanly; never truncates legal purpose titles |
| **Body Copy** | `16px` (`1rem`) / `1.55` | `17px` (`1.0625rem`) / `1.65` | `400` | Constrained to `max-width: 68ch` (`< 80ch`) for prose/explanations |
| **Secondary / Helper** | `14px` (`0.875rem`) / `1.5` | `15px` (`0.9375rem`) / `1.6` | `400` / `500` | Never smaller than `14px` for readable citizen legal text |
| **Badge / Status Chip** | `13px` (`0.8125rem`) / `1.35` | `14px` (`0.875rem`) / `1.45` | `600` | Sentence case; `letter-spacing: 0` for Devanagari conjunct safety |
| **Crypto / TX Code** | `13px` (`0.8125rem`) / `1.45` | `13px` (`0.8125rem`) / `1.45` | `500` | System monospace (`ui-monospace, monospace`) strictly for hashes/IDs |

---

### 1.4 Layout Philosophy, Primitives & Performance Standards
* **Local UI Primitives (ADR-009):** Build local accessible primitives inside `apps/citizen-web/src/components/ui/` using pinned `@radix-ui/react-dialog`, `@radix-ui/react-tabs`, `@radix-ui/react-switch`, `@radix-ui/react-tooltip`, and `@radix-ui/react-select` + Tailwind CSS. Never install or invoke the blocked `shadcn` skill.
* **Alignment & Spacing Scale:** `4px` base grid (`4, 8, 12, 16, 24, 32, 48px`). Content inside cards and ledger sections is strictly **left-aligned** (never center-aligned prose blocks) for fast eye scanning across EN, HI, and MR.
* **Max Container Width:** `1200px` centered with `16px` mobile / `24px` tablet / `32px` desktop horizontal padding.
* **React/Next.js Performance (`vercel-react-best-practices`):**
  * Use Next.js App Router Server Components (`page.tsx`) for shell layout and initial authenticated hydration where appropriate, isolating interactive state (filters, modals, React Flow canvas, file upload) into clean `'use client'` leaf components.
  * Dynamically import `@xyflow/react` via `next/dynamic(..., { ssr: false })` on Screen 2 only (`bundle-dynamic-imports`).
  * Import icons directly from `lucide-react` or tree-shakeable SVG modules (`bundle-barrel-imports`).
  * Respect `@media (prefers-reduced-motion: reduce)` across all transitions, score ring updates, and live ACK spinners.

---

### 1.5 Persistent Global Shell (`apps/citizen-web`)

Every route (`/`, `/fiduciaries/[fid]`, `/scanner`, `/history`) shares the following landmark shell:

```text
+-----------------------------------------------------------------------------------+
| [Skip to main content] (visible on :focus)                                        |
+-----------------------------------------------------------------------------------+
| [PROTOTYPE NOTICE] Simulated DPDP Prototype — Not a Registered Consent Manager    |
| Reliance, BEST & Tata integrations are local simulators only.                     |
+-----------------------------------------------------------------------------------+
| AETHER '27   [Footprint]  [AI Scanner]  [History]      [EN | हिन्दी | मराठी]  [Aarav v] |
+-----------------------------------------------------------------------------------+
| <main id="main-content" tabindex="-1">                                            |
|   ... Screen Content ...                                                          |
| </main>                                                                           |
+-----------------------------------------------------------------------------------+
| Mobile (<768px) Sticky Bottom Bar: [Footprint]   [AI Scanner]   [History]         |
+-----------------------------------------------------------------------------------+
```

**Global Shell Accessibility & Focus Rules:**
* Sticky header (`height: 64px`) + prototype banner requires `scroll-margin-top: 112px` and `scroll-margin-bottom: 76px` on `:focus` and `:target` elements so focused controls are never obscured (WCAG 2.4.11).
* `<html lang={preferred_lang}>` dynamically reflects `'en' | 'hi' | 'mr'` (WCAG 3.1.1).
* Language switcher buttons (`EN`, `हिन्दी`, `मराठी`) have `min-height: 44px`, `min-width: 44px`, `aria-pressed` state, persist via `PATCH /api/users/{user_id}/preferences` + `localStorage` key `aether_lang_v1`, and preserve current form/filter state during mid-session switching.
* Unauthenticated Entry Gate: When `GET /api/auth/me` returns `401`, `/` renders an inline **Citizen Demo Session Gate** (NOT a separate 5th route) with one-click `"Continue as Demo Citizen (Aarav)"` / `"Priya"` buttons invoking `POST /api/auth/demo-login`, clearly stating no raw phone, Aadhaar, or PAN is collected or stored.

---

## 2. Screen-by-Screen Specifications (Four Citizen MVP Screens)

### 2.1 Screen 1 — My Data Footprint (`/`)

**Primary Purpose:** Citizen privacy command center displaying deterministic privacy health, itemized score penalties, summary counts, and the 3 simulated fiduciary cards with severity/company filters.  
**API Contract:** `GET /api/dashboard/{user_id}?company={slug}&severity={level}&lang={lang}` · `POST /api/auth/demo-login` (if unauthenticated).

#### A. ASCII Layout Wireframes

**Desktop (`>= 1024px`):**
```text
+-----------------------------------------------------------------------------------+
| My Data Footprint                                                                 |
| Overview of active consents and processing risks across connected simulators.     |
+-----------------------------------------------------------------------------------+
| +--------------------------------------+  +-------------------------------------+ |
| |  [ 28 / 100 ]   Exposure Index (Demo)|  | Connected Simulators:   3           | |
| |   (Ring SVG)    Illustrative Metric  |  | Active Optional Consents: 3         | |
| |   Lower = Less  [Why is exposure 28?]|  | Required / Non-Consent:  4          | |
| |   (Non-Regulatory — Opens breakdown) |  | Active Risk Flags:       3          | |
| +--------------------------------------+  +-------------------------------------+ |
+-----------------------------------------------------------------------------------+
| Filter by Company:  (All)  [Reliance]  [BEST]  [Tata]                             |
| Filter by Status:   (All)  [Critical]  [High]  [Medium]  [Low]  [Legal Hold]      |
+-----------------------------------------------------------------------------------+
| +------------------------+  +------------------------+  +-----------------------+ |
| | Reliance        [Sim]  |  | BEST            [Sim]  |  | Tata           [Sim]  | |
| | Jio / Retail Ecosystem |  | Transit / Power        |  | Neu / Power Ecosystem | |
| | Posture Score: 68/100  |  | Posture Score: 78/100  |  | Posture Score: 70/100 | |
| |------------------------|  |------------------------|  |-----------------------| |
| | [!] 2 Risk Flags (HIGH)|  | [o] 0 Optional Active  |  | [!] 1 Risk Flag (HIGH)| |
| | [o] 1 Optional Active  |  | [*] 2 Required         |  | [o] 2 Optional Active | |
| | [*] 1 Required         |  | [#] 1 Legal Hold       |  | [*] 1 Required        | |
| | [#] 1 Legal Hold       |  | (1 Optional Off · MED) |  | [#] 1 Legal Hold      | |
| | ACK: Acknowledged      |  | ACK: Acknowledged      |  | ACK: Acknowledged     | |
| | [ Manage Permissions ] |  | [ Manage Permissions ] |  | [ Manage Permissions ]| |
| +------------------------+  +------------------------+  +-----------------------+ |
+-----------------------------------------------------------------------------------+
```

**Mobile (`360px`):**
```text
+-----------------------------------+
| My Data Footprint                 |
+-----------------------------------+
| [ 28/100 ] Privacy Exposure Index   |
| (Non-Regulatory · Lower = Better)   |
| [ Why is my exposure 28/100? ]      |
|-------------------------------------|
| Simulators: 3 | Optional: 3         |
| Legal Hold / Non-Consent: 4 | Risk:3|
+-----------------------------------+
| Company: [All v] Risk: [All v]    |
+-----------------------------------+
| Reliance — Jio / Retail  [Sim]    |
| [!] 2 Risk Flags (HIGH)           |
| [o] 1 Optional Active | 1 Req     |
| [#] 1 Legal Hold                  |
| [ Manage Permissions (44px high) ]|
+-----------------------------------+
| BEST — Transit / Power   [Sim]    |
| ...                               |
+-----------------------------------+
```

#### B. Visual Distinction Rules (Required vs Optional vs Legal Hold vs Risk Flag)
Never rely on color alone (WCAG 1.4.1). Every category indicator renders **Icon + Text Label + Border/Tint**:

| Category | Icon (16px `lucide-react`) | Text Label (EN) | Color Token |
|---|---|---|---|
| **Required** | `ShieldCheck` (lock/shield) | `Required` / `Active (Required)` | Ashoka Indigo `#1B439B` on `#EFF4FF` |
| **Optional** | `SlidersHorizontal` / `ToggleRight` | `Optional` | Civic Slate Ink `#142033` on `#EDF1F5` |
| **Legal Hold** | `Scale` / `Archive` | `Legal Hold` | Marigold Ochre `#9A4D00` on `#FFF7ED` |
| **Risk Flag** | `AlertTriangle` (HIGH/CRIT) or `Info` (MED) | `Risk Flag: HIGH` (severity explicit) | Vermilion Signal `#B42318` on `#FEF2F2` (HIGH/CRIT) or `#9A4D00` on `#FFF7ED` (MED) |

#### C. Deterministic Illustrative Privacy Exposure Index & Factor Breakdown Drawer
Clicking `"Why is my exposure {score}/100?"` expands an accessible Radix `Dialog` / inline disclosure panel backed verbatim by `privacy_exposure_index.breakdown` (explicitly labeled **Illustrative Non-Regulatory UX Indicator — Lower = Less Exposure**):
* **Baseline Exposure:** `0`
* **Active Optional Consents (`ACTIVE_OPTIONAL_CONSENTS`):** `+4` pts per enabled optional consent (`processing_basis = 'CONSENT'`, Seeded `3 × +4 = +12`)
* **Active High/Critical Risk Flags (`ACTIVE_HIGH_RISK_FLAGS`):** `+8` pts per active HIGH/CRITICAL risky purpose (Seeded `2 × +8 = +16`)
* **Active Medium Risk Flags (`ACTIVE_MEDIUM_RISK_FLAGS`, when active):** `+4` pts per active MEDIUM risky purpose
* **Unresolved Webhook DLQ / Stuck Withdrawal (`UNRESOLVED_WEBHOOK_DLQ`):** `+5` pts per stuck/DLQ consent (Seeded `0 × +5 = 0`)
* **Non-Consent & Non-Discretionary Items (`LEGITIMATE_USE` / `ESSENTIAL_FOR_SERVICE` / `STATUTORY_RETENTION_HOLD`):** `0` pts (explicitly noted: *"Required service delivery, Sec 7 legitimate-use, and statutory retention obligations do not add optional-consent exposure points."*)
* **Seeded Total:** `12 + 16 = 28/100` (mapped to `100 - 28 = 72/100` on the blueprint's inverse sample figure) -> drops live to **`16/100`** when Reliance Retail Loyalty (`+4` optional `+8` high-risk) is withdrawn!

#### D. Component Hierarchy (`apps/citizen-web/src/components/footprint/`)
* `FootprintPage` (Server/Client boundary shell)
  * `DemoLoginGate` (renders if unauthenticated)
  * `PrivacyExposureIndexCard` (SVG progress ring with `role="img"` + `aria-label`, textual illustrative non-regulatory summary, and `ExposureBreakdownDrawer`)
  * `SummaryMetricsBar` (`<dl>` definition list of 4 KPI counters)
  * `FootprintFilterBar` (Company filter buttons + Severity filter buttons, synced with URL searchParams & API query params)
  * `FiduciaryCardGrid`
    * `FiduciaryCard` (Simulator badge, DPDP posture score, 4 categorized count pills, `last_webhook_status` indicator, `Manage Permissions` link to `/fiduciaries/[slug]`)

#### E. Breakpoints & Responsive Behavior
* **`< 640px` (Mobile):** Single-column stacked layout; filters collapse into accessible select dropdowns or horizontally wrapped chips (`flex-wrap`, zero horizontal overflow); `Manage Permissions` spans 100% width (`min-height: 44px`).
* **`640px – 1023px` (Tablet):** 2-column top summary (`Score` + `KPI Grid`), 2-column fiduciary grid (`Reliance`, `BEST`, `Tata` wraps cleanly to row 2).
* **`>= 1024px` (Desktop):** 12-column grid (`5 cols` Score Card + `7 cols` Summary Metrics), 3-column fiduciary card row (`Reliance`, `BEST`, `Tata`).

#### F. Screen States
* **Empty State:** When active filters return `0` fiduciaries (e.g., `BEST` + `CRITICAL`), display clear directional message: *"No simulated companies match 'BEST' with severity 'CRITICAL'."* + single `"Reset Filters"` button (`44x44px`).
* **Loading Skeleton State:** `aria-busy="true"` container displaying structural skeletons for the Score Ring (`120px` circle), 4 metric tiles, and 3 fiduciary cards with exact final heights (zero CLS layout shift).
* **Error State:** `role="alert"` inline banner preserving header & filters; differentiates `401` (expired demo session -> `"Sign in again"`) from network/API `5xx` (`"Could not load your footprint. Retry"`).
* **Success / Confirmation State:** When navigated back from Screen 2 after a withdrawal, displays an `aria-live="polite"` banner: *"Illustrative Privacy Exposure Index dropped to 16/100 following Reliance withdrawal confirmation."*

#### G. Accessibility & Multilingual Guidelines (Screen 1)
* **Targets:** All filter chips, breakdown trigger, and `Manage Permissions` buttons `>= 44x44px` (exceeds WCAG 2.5.8 `24x24px` AA).
* **ARIA Live Regions:** Filter results announce `"Showing 1 of 3 simulated companies"` inside an `aria-live="polite"` region.
* **EN/HI/MR Localization:** Company names keep recognizable brand anchors alongside localized sector labels (`Reliance — Jio / Retail (सिम्युलेटर)` / `रिलायन्स — जिओ / रिटेल (सिम्युलेटर)`). Numbers use tabular numerals; filters wrap cleanly when Hindi/Marathi labels expand by ~30%.

---

### 2.2 Screen 2 — Company Detail View (`/fiduciaries/[fid]`)

**Primary Purpose:** Inspect every purpose for a single simulated fiduciary (`reliance`, `best`, `tata`, or UUID), understand data flows visually and via accessible text, grant/withdraw optional permissions with 1-tap parity, and understand why Legal Hold blocks deletion.  
**API Contracts:** `GET /api/fiduciaries/{fid}/consents?lang={lang}` · `POST /api/consents/toggle` (`Idempotency-Key`) · `POST /api/consents/delete-request` (`Idempotency-Key`).

#### A. ASCII Layout Wireframes

**Desktop (`>= 1024px`):**
```text
+-----------------------------------------------------------------------------------+
| < Back to My Data Footprint                                                       |
| Reliance — Jio / Retail (Simulator)    [Software Simulator — Not Real Integration] |
| Category: Telecom & Retail   Posture Score: 68/100   Webhook: [Online / ACK OK]   |
+-----------------------------------------------------------------------------------+
| Data Flow View                              View Mode: [Diagram] [Accessible List]|
| +-------------------------------------------------------------------------------+ |
| | [Citizen Consent Mgr] ---> [Retail Loyalty & Ads] ---> [PAUSED/ACTIVE]        | |
| |                       ---> [Jio Telecom KYC]      ---> [ACTIVE | LEGAL HOLD]  | |
| +-------------------------------------------------------------------------------+ |
+-----------------------------------------------------------------------------------+
| Filter Purposes: (All)  [Active (Required)]  [Optional]  [Legal Hold]  [Risk Flag]|
+-----------------------------------------------------------------------------------+
| PURPOSE CARD 1 — [Active (Required)]  [Legal Hold]  [Sec 7(e) Legal Duty]        |
| Jio Telecom Service & KYC Compliance (Data: Subscriber Identity & Telecom KYC)    |
| • Required to keep your Jio mobile connection and regulatory verification active. |
| • Retained under statutory DoT / TRAI telecom licensing regulations.              |
| • Ground: LEGITIMATE_USE (Sec 7(e)) · Criticality: ESSENTIAL · Retention: HOLD    |
| Legal Hold: DPDP Sec 8(7) + DoT License Condition · Hold Until: 18/01/2032        |
| [Toggle Locked: Statutory Duty] [Request Data Deletion -> Blocked by Legal Hold]  |
+-----------------------------------------------------------------------------------+
| PURPOSE CARD 2 — [Optional]  [Risk Flag: HIGH]  [Ground: CONSENT (Sec 6)]         |
| Reliance Retail Loyalty & Personalized Offers (Data: Purchase History & Ad ID)     |
| • Analyzes shopping history across JioMart and Retail stores to build ad profiles.|
| • Shares behavioral segments with cross-ecosystem promotional campaigns.          |
| • Optional (DPDP Sec 6): Stopping this will NOT affect Jio mobile service/billing.|
| States: Consent=Granted | Processing=Active | Deletion=None | Retention=7yr Audit |
| Webhook: Acknowledged (SIM-REL-... · kid: rel-in-v1) · [View 7-Yr Notice]         |
| [ Withdraw Consent & Stop Processing ]                                            |
+-----------------------------------------------------------------------------------+
| (When viewing BEST Sec 7(a) Pass):                                                |
| PURPOSE CARD — [Active (Required)] [Ground: LEGITIMATE_USE Sec 7(a) Voluntary]    |
| Chalo/BEST Bus Commute Pass Validation (Essential for pass validation service)    |
| • Citizen provided pass data voluntarily; Sec 7(a) allows indicating non-consent. |
| [ Indicate Non-Consent & Stop Processing (Sec 7(a)) ] *(warns: pauses bus pass)*  |
+-----------------------------------------------------------------------------------+
```

**Mobile (`360px`):**
```text
+-----------------------------------+
| < Back to Footprint               |
| Reliance — Jio / Retail [Sim]     |
| [Simulated Webhook Online]        |
+-----------------------------------+
| Data Flow   [Diagram | List View] |
| (Scrollable / Tap-to-Expand List) |
+-----------------------------------+
| [Optional]  [Risk Flag: HIGH]     |
| Reliance Retail Loyalty & Ads     |
| • Bullet 1 ...                    |
| • Bullet 2 ...                    |
| • Bullet 3 ...                    |
| Status: Granted | Active          |
| [ Withdraw Consent & Stop Proc. ] |
+-----------------------------------+
```

#### B. Mini Interactive Data-Flow Diagram (`@xyflow/react`) + Mandatory Accessible Fallback
* **Visual Graph:** Renders backend `data_flow_graph` (`nodes`, `edges`) showing:
  1. **Citizen Consent Manager** (`source`)
  2. **Each Purpose Category** (e.g., `Jio Telecom KYC`, `Retail Loyalty Ads`)
  3. **Processing Status Node** (`ACTIVE` Indigo, `PAUSED` Ochre, `STOPPED` Emerald)
  4. **Simulator / Retention State Node** (`ACTIVE`, `PAUSED`, `DELETED`, `LEGAL_HOLD`)
* **WCAG 2.2 Keyboard & Screen-Reader Parity (Critical):**
  * `@xyflow/react` canvas drag/pan is supplemented by a segmented **View Mode Toggle (`Diagram | Accessible List`)** positioned immediately above the canvas (`min-height: 44px`).
  * Even when `Diagram` is active, a visually clean (or toggleable) structured HTML list (`<ol aria-label="Data flow summary">`) mirrors every node and edge in logical reading order so screen readers never hit an opaque `<svg>`/`<div>` graph.
  * Zoom In (`+`), Zoom Out (`-`), and Fit View buttons are native `<button>` elements (`44x44px`) eliminating drag-only dependency (WCAG 2.5.7).

#### C. Categorized Purpose Cards & Explicit Modal Semantics
Each `PurposeItem` from `GET /api/fiduciaries/{fid}/consents` displays:
1. **Classification Badges (`ui_classifications[]`) & Orthogonal Legal/Criticality/Retention Pills:** All applicable badges with **Icon + Text + Color**: `Active (Required)`, `Optional`, `Legal Hold`, `Risk Flag` (`LOW/MEDIUM/HIGH/CRITICAL`), explicitly separated from:
   - **Legal Ground (`processing_basis`):** `CONSENT` (Sec 6) or `LEGITIMATE_USE` (Sec 7 + `legitimate_use_subground`)
   - **Criticality (`service_criticality`):** `ESSENTIAL_FOR_SERVICE` or `OPTIONAL`
   - **Retention (`retention_constraint`):** `STATUTORY_RETENTION_HOLD` or `NONE_BEYOND_RULE4_AUDIT`
   All **five independent lifecycle states** (`Consent`, `Processing`, `Deletion`, `Retention`, `Webhook`) and a `"View Preceding Notice (7-Yr Record)"` drawer (`GET /api/notices/{notice_version_id}`) appear cleanly on every card.
2. **Three-Bullet Plain-Language Summary:** Strictly renders `localized_summary.bullets[0..2]` in `en`, `hi`, or `mr` (`max-width: 68ch`), plus `data_type` and `localized_summary.withdrawal_consequence`.
3. **Control Semantics by Legal Ground (`processing_basis` + `legitimate_use_subground`):**
   * **Non-Discretionary Sec 7(b)–(j) Statutory Duties (`processing_basis === 'LEGITIMATE_USE'` with `SEC_7E_LEGAL_DUTY`, etc.):** Toggle renders `aria-disabled="true"` explaining DPDP Sec 7 statutory duty & retention (`422 NON_DISCRETIONARY_STATUTORY_GROUND`).
   * **Voluntary Sec 7(a) Legitimate Use (`processing_basis === 'LEGITIMATE_USE'` with `SEC_7A_VOLUNTARY`, e.g., *Chalo/BEST Bus Commute Pass*):** Citizen IS **NOT** blocked from objecting — renders primary cessation action **`"Indicate Non-Consent & Stop Processing"`** (`action: "INDICATE_NON_CONSENT"` / `REQUEST_CESSATION`), opening a confirmation dialog disclosing any `ESSENTIAL_FOR_SERVICE` consequence (e.g., pass validation pauses) before sending a signed webhook to stop processing.
   * **Section 6 Consent (`processing_basis === 'CONSENT'`):**
     * When `consent_status === 'GRANTED'`: Primary outlined/crimson action button labeled **`"Withdraw Consent & Stop Processing"`** (`44px` height).
     * When `consent_status === 'NOT_GRANTED'` / `'CONSENT_DENIED'` / `'WITHDRAWN'`: Primary action button labeled **`"Grant Consent"`** alongside optional **`"Deny Consent"`** (`action: "DENY"`, logged as `CONSENT_DENIED`) when `NOT_GRANTED` — exact one-tap parity (DPDP Sec 6(4)). Withdrawal affects only processing grounded in that consent.
   * **Explicit Withdrawal Confirmation Modal (Radix `Dialog`):**
     * Title: `"Withdraw Consent & Stop Processing"`
     * Body: Purpose title + explicit retention boundary box: *"This instructs the simulated fiduciary to pause/stop processing for this purpose. It does NOT immediately erase records subject to legal retention."*
     * Optional selector (`reason_code`): `"Reason for withdrawal (optional)"` enum dropdown (`NO_LONGER_NEEDED`, `PRIVACY_CONCERN`, `EXCESSIVE_PROFILING`, `PREFER_ALTERNATIVE`, `OTHER`) — zero free-text PII input into immutable 7-year audit logs.
     * Buttons: `"Cancel"` (secondary) and `"Confirm Withdrawal"` (primary Vermilion `#B42318` button, triggers `POST /api/consents/toggle` with freshly generated UUIDv4 `Idempotency-Key` stored per click attempt to prevent double-submit).
   * **Separate `"Request Data Deletion"` Flow:**
     * Shown explicitly as a **secondary action** (`"Request Data Deletion"`) distinct from withdrawal so citizens never confuse cessation with erasure (`retention-separation` rule).
     * **Case A — Purpose with Legal Hold (`legal_hold_reason != null` or `retention_status === 'FIDUCIARY_LEGAL_HOLD'`):** Shows persistent statutory retention metadata (`legal_hold_reason`, `legal_hold_basis`, `legal_hold_expires_at` formatted `DD/MM/YYYY`). Triggering `"Request Data Deletion"` calls `POST /api/consents/delete-request` -> handles `422 LEGAL_HOLD_ACTIVE` -> renders clear inline Legal Hold Explanation Banner (*"Deletion blocked by statutory legal hold: {legal_hold_basis} until {DD/MM/YYYY}. This block (`BLOCKED_BY_LEGAL_HOLD`) has been recorded in your audit history."*).
     * **Case B — Withdrawn Optional Purpose (No Legal Hold):** Enabled once `consent_status === 'WITHDRAWN'`; modal clarifies *"Simulated deletion request — updates mock simulator state to DELETED; does not prove real-world company database deletion."* -> calls `POST /api/consents/delete-request` (`202 Accepted`).
     * **Case C — Still Active Optional Purpose:** Explains `"Withdraw consent before requesting deletion"` (`409 WITHDRAW_BEFORE_DELETION` prevention).

#### D. Live Webhook Dispatch & ACK Indicator
Immediately upon `202 Accepted` from `POST /api/consents/toggle` or `/delete-request`, the purpose card displays a live 3-step stepper inside an `aria-live="polite"` status strip:
1. `Instruction Saved (PENDING)`
2. `Outbound Signed Webhook Dispatched (DISPATCHED / RETRYING · outbound kid)`
3. `Simulated Fiduciary Verified & Acknowledged (ACKNOWLEDGED · inbound kid · Ref: SIM-REL-...)`
* Polls `GET /api/fiduciaries/{fid}/consents` every `1.5s` (capped at 10 polls / 15s, stopping immediately on `ACKNOWLEDGED` or `FAILED_DLQ`) so the React Flow diagram, processing badge (`ACTIVE -> PAUSED -> STOPPED`), and score update smoothly in real time.

#### E. Component Hierarchy (`apps/citizen-web/src/components/fiduciary/`)
* `FiduciaryDetailView`
  * `FiduciaryHeaderCard` (Simulator notice badge, posture score, webhook online badge)
  * `DataFlowSection` (`DataFlowDiagram` via `next/dynamic` + `DataFlowAccessibleList` fallback)
  * `PurposeFilterTabs`
  * `PurposeCardList` -> `PurposeCard` (Badges, 3-bullet summary, Legal Hold metadata box, Toggle/Withdraw button, Separate Delete button, `WebhookAckStepper`)
  * `WithdrawConfirmationDialog` (Radix `Dialog` with focus trap)
  * `DeletionRequestDialog` (Radix `Dialog` handling legal-hold vs eligible deletion)

#### F. States, Breakpoints & Accessibility
* **Breakpoints:** Mobile `<768px` defaults Data Flow to compact `Accessible List` (with option to expand diagram) so citizens don't struggle pinching a tiny flow canvas on a 360px phone; Desktop `>=1024px` defaults to `Diagram` alongside toggleable `List`.
* **Empty State:** Filtered purpose tab has 0 matches -> `"No purposes in '{category}' category for this fiduciary."` + `"Show All Purposes"`.
* **Loading Skeleton:** Header bar + `240px` flow skeleton + 3 purpose card skeletons.
* **Error State:** `404` unknown fiduciary -> directional `"Company simulator not found. Return to My Data Footprint."`; `422` mandatory/legal hold -> structured explanation banner (never generic `"Error 422"`).
* **Focus Management:** Closing confirmation modal returns focus cleanly to the triggering button (`Withdraw` or `Request Data Deletion`); when `Withdraw` transitions into `Grant Consent`, focus moves safely to the card heading or status live region so keyboard users are never stranded.
* **EN/HI/MR Localization:** All 3 bullets, `withdrawal_consequence`, `legal_hold_reason`, modal copy, and `DD/MM/YYYY` expiry dates localize seamlessly.

---

### 2.3 Screen 3 — AI Notice & Screenshot Scanner (`/scanner`)

**Primary Purpose:** Enable citizens to upload a signup screenshot/PDF or paste dense terms, receive plain-language dark-pattern screening in English, Hindi, or Marathi, inspect quoted evidence separately from AI interpretation, and review a strictly non-mutating Draft Card.  
**API Contracts:** `POST /api/notice/analyze` (`multipart/form-data` or `application/json`) · `GET /api/notice/analyses/{user_id}`.

#### A. ASCII Layout Wireframes

**Desktop (`>= 1024px`):**
```text
+-----------------------------------------------------------------------------------+
| AI Privacy Notice & Screenshot Scanner                                            |
| Screen signup screenshots or policy text for hidden dark patterns (Advisory Only).|
+-----------------------------------------------------------------------------------+
| +--------------------------------------+  +-------------------------------------+ |
| | INPUT PANEL                          |  | ANALYSIS OUTPUT & DRAFT CARD        | |
| | Output Language: [EN] [हिन्दी] [मराठी] |  | [!] Human Review Recommended        | |
| |                                      |  | (Screening aid only — not legal     | |
| | Tab: [Upload File]  [Paste Text]     |  |  advice. Confidence/Risk threshold) | |
| | +----------------------------------+ |  |-------------------------------------| |
| | | Drop PNG, JPG, WEBP or PDF <=5MB | |  | [PII Guard: 2 entities redacted]    | |
| | |         [ Choose File ]          | |  | Overall Risk: 0.86 (HIGH)           | |
| | +----------------------------------+ |  | Plain Summary (HI/MR/EN): ...       | |
| |                                      |  |-------------------------------------| |
| | Quick Demo Presets:                  |  | ISSUE 1: Pre-Ticked Checkbox [CRIT] | |
| | [Sample: Telecom Signup Dark Pattern]|  | Confidence: 94% [========= ]        | |
| | [Sample: Transit App Excessive GPS]  |  | > Direct Quote: "Receive partner    | |
| |                                      |  |   offers [x] pre-checked"           | |
| | Privacy Notice: Fail-closed local   |  | AI Interpretation: Pre-selected box | |
| | PII/OCR scrub; unverified tiers run |  | violates free/affirmative consent.  | |
| | synthetic presets only.             |  |-------------------------------------| |
| |                                      |  |-------------------------------------| |
| | [ Analyze Notice ]                   |  | REVIEWABLE DRAFT CARD (READ-ONLY)   | |
| +--------------------------------------+  | Status: DRAFT_REVIEW_ONLY           | |
|                                           | Active Consents Modified: No        | |
|                                           | • Uncheck marketing box before next | |
|                                           +-------------------------------------+ |
+-----------------------------------------------------------------------------------+
| Recent Scans (No Raw Files Stored)                                                |
| [29/12/2026 14:20] Telecom Preset (HI) · Risk 0.86 · Draft Only · [View Report]   |
+-----------------------------------------------------------------------------------+
```

**Mobile (`360px`):**
```text
+-----------------------------------+
| AI Notice & Screenshot Scanner    |
| Output Lang: [EN | हिन्दी | मराठी] |
+-----------------------------------+
| [Upload File]  [Paste Text]       |
| [ Choose File (PNG/JPG/WEBP/PDF) ]|
| Presets:                          |
| [Sample: Telecom Dark Patterns]   |
| [Sample: Transit Excessive GPS]   |
| [ Analyze Notice (44px high) ]    |
+-----------------------------------+
| [!] Human Review Recommended      |
| [PII Guard: 2 identifiers masked] |
| Overall Risk: 0.86 (HIGH)         |
+-----------------------------------+
| ISSUE 1: Pre-Ticked Box [CRIT]    |
| Confidence: 94% [========= ]      |
| > Direct Quote: "..."             |
| AI Interpretation: ...            |
+-----------------------------------+
| REVIEWABLE DRAFT CARD (READ-ONLY) |
| Active Consents Modified: No      |
| • Suggested citizen action...     |
+-----------------------------------+
```

#### B. Strict Structural Requirements
1. **Input Controls:**
   * **File Upload:** Accepts `image/png`, `image/jpeg`, `image/webp`, `application/pdf` (`<= 5 MB`). Always includes a keyboard-focusable `<input type="file">` styled via a `44x44px` button (`Choose File`) alongside drag-and-drop (WCAG 2.5.7). Shows selected filename, byte size, and `"Remove file"` button (`44x44px`).
   * **Text Paste:** `<label>` + `<textarea>` (`maxLength = 30000`), live character count (`e.g., 1,420 / 30,000 characters`).
   * **Sample Presets:** Two one-click buttons mapped directly to `openapi.yaml` `sample_preset` enum:
     * `telecom_signup_dark_patterns` (*"Sample: Telecom Signup Dark Patterns"*)
     * `transit_app_excessive_gps` (*"Sample: Transit App Excessive GPS"*)
   * **Output Language Selector:** Radio group / segmented buttons (`English`, `हिन्दी`, `मराठी`) controlling `output_lang`. Defaults to user's `preferred_lang`.
2. **Pre-AI Fail-Closed Privacy Assurance Indicator:**
   * Before submit: concise banner driven by runtime capability state: in `hackathon_synthetic_demo` or when `AI_DPA_VERIFIED=false`, upload/custom-text submission is locked with notice *"Synthetic-Only Mode: Provider privacy/DPA gate inactive. Only built-in sample presets run externally; personal uploads are blocked fail-closed."* When `paid_api`/`vertex_zdr` + `AI_DPA_VERIFIED=true` + `OCR_PII_MASKING_ENABLED=true`, indicates RAM-only EXIF stripping and fail-closed PII scrubbing (`AI_PRIVACY_GUARD_UNAVAILABLE` if scrubber errors).
   * After submit: displays `pii_redacted` status chip and exact `redacted_entity_count` (e.g., `"Local PII Guard: 2 sensitive identifiers masked before AI screening"`).
3. **Human Review Banner (Mandatory Threshold Gate):**
   * Automatically rendered whenever `requires_human_review === true` (backend triggers when any finding `confidence < 0.70` OR `overall_risk_score > 0.70`).
   * Uses Marigold Ochre (`#9A4D00` on `#FFF7ED`) with `AlertCircle` icon and explicit text: *"Screening aid only — not certified legal advice. {human_review_reason}"*.
4. **Strict Visual Separation: Direct Document Evidence vs. AI Model Interpretation:**
   * Every `NoticeIssue` renders two visually distinct stacked compartments inside the finding card:
     * **Compartment 1 — Direct Document Evidence (`evidence_quote`):** Neutral slate inset (`#EDF1F5`) with left quote border (`#475569`) and label `"Direct Document Evidence"`. Quotes exact document text or visual region verbatim.
     * **Compartment 2 — AI Model Interpretation (`interpretation` + `recommendation_localized`):** White surface with label `"AI Model Interpretation"`, plain-language explanation in `output_lang`, and localized recommendation.
   * **Badges & Confidence Bar:** Issue type (`BUNDLED_CONSENT`, `PRE_TICKED_CHECKBOX`, `EXCESSIVE_COLLECTION`, `UNCLEAR_PURPOSE`, `MISSING_WITHDRAWAL`, `SUSPICIOUS_DARK_PATTERN`), Severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW` with icon+text+color), and accessible `<div role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}>` confidence meter (`0.00–1.00` formatted as `%`).
5. **Non-Mutating Reviewable Draft Card (`reviewable_draft_card`):**
   * Explicitly binds to `status: "DRAFT_REVIEW_ONLY"` and `mutated_consents: false`.
   * Displays a locked shield pill: `"Advisory Draft Only — Zero Consents Changed"`.
   * Renders `suggested_actions[]` as a read-only guidance checklist (NO `"Apply to My Consents"` auto-mutation button!).
6. **Extracted Categories & Purposes Accordion/Table:**
   * Lists `extracted_data_categories[]` (`MANDATORY_FOR_SERVICE`, `OPTIONAL`, `POTENTIALLY_EXCESSIVE` with `evidence_quote`) and `declared_purposes[]` (`is_mandatory`, `evidence_quote`).

#### C. Component Hierarchy (`apps/citizen-web/src/components/scanner/`)
* `NoticeScannerView`
  * `ScannerInputForm` (`FileUploadDropzone`, `NoticeTextArea`, `SamplePresetBar`, `OutputLanguageSelector`, `PiiAssuranceStrip`)
  * `ScannerAnalysisPanel`
    * `HumanReviewBanner` (conditional on `requires_human_review`)
    * `PiiRedactionSummaryBadge`
    * `OverallRiskSummaryCard`
    * `DetectedIssueCard` (Severity + Confidence bar + `DirectEvidenceBlock` + `AiInterpretationBlock`)
    * `ExtractedDataTable`
    * `ReviewableDraftCard` (strictly advisory, `DRAFT_REVIEW_ONLY`)
  * `RecentAnalysesList` (`GET /api/notice/analyses/{user_id}`)

#### D. States, Breakpoints, Accessibility & Localization
* **Empty State:** Initial view before first scan shows clear onboarding guidance + the 2 one-click Sample Presets so citizens/judges can test immediately in 1 click.
* **Loading Skeleton / Progress State:** Multi-stage accessible status announcement (`aria-live="polite"`): `"Stripping metadata and scrubbing personal numbers locally -> Analyzing notice structure in {lang}..."` with skeleton placeholders (keeps input form state intact).
* **Error States (Preserving User Input):**
  * `413 PAYLOAD_TOO_LARGE`: `"File exceeds 5 MB limit (or text exceeds 30,000 characters). Choose a smaller file or trim the text."` (`role="alert"`, focus stays near file control).
  * `415 UNSUPPORTED_MEDIA_TYPE`: `"Unsupported file format. Upload PNG, JPG, WEBP, or PDF only."`
  * `422 EMPTY_OR_UNREADABLE_NOTICE`: `"Could not extract readable text from this file. Try a sharper screenshot or paste the notice text directly."`
  * `429 RATE_LIMIT_EXCEEDED`: `"Too many scan requests. Wait a moment and retry."`
  * `503 AI_PRIVACY_GUARD_UNAVAILABLE`: `"Local PII/OCR redaction guard could not verify your document safely. Upload blocked — nothing was sent to AI."`
  * `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`: `"External AI screening for custom files/text is disabled without verified provider zero-retention/DPA. Use a built-in synthetic sample preset instead."`
  * `503 AI_PROVIDER_UNAVAILABLE`: `"AI screening service is temporarily unavailable. Your text/file was not stored. Retry shortly."`
* **Breakpoints:** `<1024px` single-column stack; `>=1024px` `5/7` split (`Input` left, `Analysis & Draft Card` right).
* **Localization:** Output language selector (`EN / HI / MR`) works independently or synced with global language; Devanagari quotes and AI summaries use `17px / 1.65` line-height and `<68ch` line length.

---

### 2.4 Screen 4 — Consent History & Export (`/history`)

**Primary Purpose:** Provide an immutable chronological audit ledger of every consent instruction, webhook dispatch, and legal-hold event, interactive cryptographic receipt verification, and downloadable Rule 4-aligned JSON/PDF exports with an honest proof boundary.  
**API Contracts:** `GET /api/audit/history/{user_id}?fiduciary={slug}&page={n}&limit=20` · `GET /api/audit/receipts/{receipt_id}/verify` · `GET /api/audit/export/{user_id}?format={json|pdf}&fiduciary_slug={slug}` · (`GET /api/audit/verify-chain/{user_id}` when checking full chain).

#### A. ASCII Layout Wireframes

**Desktop (`>= 1024px`):**
```text
+-----------------------------------------------------------------------------------+
| Consent History & Verifiable Exports                                              |
| Seven-year consent artefact log (simulated environment).                          |
|                                                                                   |
| Filter Company: [All] [Reliance] [BEST] [Tata]   [Download JSON]  [Download PDF]  |
+-----------------------------------------------------------------------------------+
| PROOF BOUNDARY — WHAT THIS EXPORT PROVES VS. DOES NOT PROVE                       |
| +--------------------------------------+  +-------------------------------------+ |
| | What this export PROVES:             |  | What this export DOES NOT PROVE:    | |
| | • Exact timestamped user instruction |  | • Real-world DB erasure at Reliance,| |
| | • Notice snapshot SHA-256 hash       |  |   BEST, or Tata production systems  | |
| | • Sharing & Consent/Denial events   |  | • DPBI statutory certification      | |
| | • Anchored SHA-256 chain & mock ACK  |  |   (Prototype only)                  | |
| +--------------------------------------+  +-------------------------------------+ |
+-----------------------------------------------------------------------------------+
| TIMELINE (Newest First)                                                           |
| +-------------------------------------------------------------------------------+ |
| | #42 · 18/01/2027 14:32:10 IST · Reliance (Simulator)                          | |
| | Action: WITHDRAWAL_ACKNOWLEDGED / PROCESSING_STOPPED                          | |
| | Transition: [GRANTED -> WITHDRAWN]  [ACTIVE -> STOPPED]  Webhook: [ACK OK]    | |
| | Simulator TX: SIM-REL-20270118-9F2A   Chain Hash: 8a91f3...c02b  [Copy Hash]  | |
| | [ Verify Receipt Integrity ]   [ View Technical Details v ]                   | |
| +-------------------------------------------------------------------------------+ |
| | #41 · 18/01/2027 14:32:08 IST · Reliance (Simulator)                          | |
| | Action: WITHDRAWAL_REQUESTED                                                  | |
| | Transition: [GRANTED -> WITHDRAWAL_REQUESTED]  Webhook: [PENDING -> ACK]      | |
| +-------------------------------------------------------------------------------+ |
| Pagination:  Showing 1–20 of 24 events        [< Previous]  Page 1 of 2  [Next >] |
+-----------------------------------------------------------------------------------+
```

**Mobile (`360px`):**
```text
+-----------------------------------+
| Consent History & Exports         |
| Company: [All v]                  |
| [Download JSON] [Download PDF]    |
+-----------------------------------+
| PROOF BOUNDARY                    |
| Proves: Instruction, snapshot     |
| hash, SHA-256 chain, mock ACK sig |
| Does NOT prove: Real DB erasure   |
+-----------------------------------+
| #42 · 18/01/2027 14:32:10 IST     |
| Reliance (Simulator)              |
| WITHDRAWAL_ACKNOWLEDGED           |
| [Granted -> Withdrawn] [ACK OK]   |
| [ Verify Receipt Integrity ]      |
| [ View Hashes & Details v ]       |
+-----------------------------------+
| [< Prev]   Page 1 of 2   [Next >] |
+-----------------------------------+
```

#### B. Required Interactive Elements & Data Mapping
1. **Explicit Proof Boundary Box (Always Visible):**
   * Two-column contrast panel rendered cleanly above the timeline and included in JSON `export_metadata` and PDF header:
     * **What This Export Proves:** Recorded citizen instruction (including `CONSENT_GRANTED`, `CONSENT_DENIED`, `WITHDRAWAL_*`) with IST timestamp, accompanying `notice_snapshot_hash`, non-PII transferee `sharing_metadata`, unbroken SHA-256 chain anchored to an independent `audit_hash_roots` checkpoint, and simulated fiduciary ACK signature verification.
     * **What This Export Does NOT Prove:** Real-world enterprise database deletion or DPBI registration/compliance certification.
2. **Downloadable Exports:**
* **`Download Signed JSON`** (`GET /api/audit/export/{user_id}?format=json&fiduciary_slug={optional}`): Downloads machine-readable Rule 4 First Schedule Part B Item 4(b) JSON containing `export_metadata`, `chain_integrity_verified`, `anchor_proof` (`audit_hash_roots` signed root), `receipt_public_keys` (multi-key Ed25519 map by `key_id`), and `events[]`.
* **`Download Audit PDF`** (`GET /api/audit/export/{user_id}?format=pdf&fiduciary_slug={optional}`): Downloads programmatic **ReportLab** human-readable PDF ledger carrying explicit `"Simulated Demonstration Audit Record"` watermark/banner (max 500 events/export).
* Buttons show inline `"Preparing export..."` busy indicator without navigating away.
3. **Chronological Event Timeline Cards (`AuditTimelineItem`):**
* **Timestamp:** Always formatted in Indian standard **`DD/MM/YYYY HH:mm:ss`** IST (`multilingual-indian-ux`).
* **State Transitions (`before_state -> after_state`) & Rule 4 Metadata:** Renders plain-language localized state change chips (`Granted -> Withdrawn`, `Active -> Stopped`, `Not Granted -> Denied`, `None -> Blocked by Legal Hold`) plus `processing_basis`, `notice_snapshot_hash`, and `sharing_metadata` (when present).
* **Webhook Dispatch & ACK Status Badge:** Icon + text + color for `NOT_APPLICABLE`, `PENDING`, `DISPATCHED`, `RETRYING`, `ACKNOWLEDGED`, `FAILED_DLQ`.
* **Expandable Technical Proof Drawer (`<details>` / Radix Accordion):** Reveals `user_chain_seq`, `event_hash`, `prev_event_hash`, `simulator_tx_ref`, and a `"Copy Hash"` button (`44x44px`) that announces `"Hash copied"` via `aria-live="polite"`.
4. **`Verify Receipt Integrity` Modal / Panel:**
   * Available on any timeline event with `receipt_id != null`.
   * Calls `GET /api/audit/receipts/{receipt_id}/verify` (and `GET /api/audit/roots/{user_id}` when inspecting root checkpoints).
   * Renders verification report:
     * **`signature_valid`:** `PASS` (Banyan Emerald `#0D6E4F` + `CheckCircle2` icon — *"Ed25519 Receipt Signature Valid"*) or `FAIL` (Vermilion `#B42318` + `XCircle` icon — *"Signature Mismatch"*).
     * **`hash_chain_valid`:** `PASS` (*"SHA-256 Audit Hash Chain Intact"*) or `TAMPERED` (*"Hash Chain Discontinuity Detected"*).
     * **`anchor_verified`:** `PASS` (*"Independent Audit Hash Root Checkpoint Match"*) or `FAIL` (*"Root Anchor Mismatch"*).
     * **`receipt_ref`**, **`verified_at`** (`DD/MM/YYYY HH:mm:ss` IST), and **`scope_notice`**.

#### C. Component Hierarchy (`apps/citizen-web/src/components/history/`)
* `ConsentHistoryView`
  * `HistoryToolbar` (Company filter + `ExportButtons` for JSON/PDF)
  * `ProofBoundaryCard` ("What this proves vs. does not prove")
  * `AuditTimelineList` -> `AuditTimelineItemCard` (IST timestamp, state transition chips, webhook status badge, expandable crypto hashes, `Verify Receipt Integrity` trigger)
  * `PaginationControls` (`Previous` / `Next` >= `44x44px`)
  * `ReceiptVerificationDialog` (Radix `Dialog`, live call to `/api/audit/receipts/{receipt_id}/verify`)

#### D. States, Breakpoints, Accessibility & Localization
* **Empty State:** If filtered fiduciary has no events -> `"No consent activity recorded for {fiduciary} yet."` + `"Show All History"`.
* **Loading State:** Toolbar skeleton + 4 timeline row skeletons (`aria-busy="true"`).
* **Error State:** Failed export download or verification check triggers `role="alert"` inline banner with retry action; verification modal preserves focus inside dialog when showing error.
* **Breakpoints:** `<640px` timeline cards stack transition chips vertically, export buttons fill full row cleanly (`44px` height), hashes wrap with `break-all` inside scrollable/expandable box (never causes page-wide horizontal overflow!).
* **Localization:** Timeline actions, state labels, Proof Boundary bullets, and Verification Pass/Fail messages localize cleanly in EN/HI/MR while preserving exact `DD/MM/YYYY HH:mm:ss` dates and un-translated monospace `event_hash` / `SIM-REL-...` identifiers.

---

## 3. Supporting / Stretch Scope: Admin & Auditor Console (`apps/admin-web`)

> [!NOTE]
> **Strict Architectural Separation (`separate-apps`, ADR-008):** `apps/admin-web` runs as an independent Next.js deployment on port `3001` with its own `aether_admin_session` RBAC realm (`/api/admin/*`). It is **Supporting / Stretch Scope** for DPO/Auditor telemetry and simulator QA — **NOT** a 5th citizen screen.

### 3.1 Four Supporting Routes & RBAC Matrix

| Route | Screen Title | Primary APIs | `DPO_VIEWER` | `AUDITOR` | `ADMIN` |
|---|---|---|---|---|---|
| `/` | Simulator Health & Latency | `GET /api/admin/fiduciaries/health` | Read | Read | Read |
| `/webhooks` | Webhook Outbox, DLQ Retry & Key Lifecycle | `GET /api/admin/webhooks/deliveries`, `POST /api/admin/webhooks/{delivery_id}/retry`, `POST /api/admin/webhooks/keys/rotate`, `POST /api/admin/webhooks/keys/{kid}/revoke` | Read | Read + **DLQ Retry** | Read + DLQ Retry + **Key Rotate/Revoke** |
| `/audit` | Pseudonymous Hash-Chain & Root Anchor Verifier | `GET /api/admin/audit/events`, `GET /api/audit/roots/{user_id}` | Read | Read + Verify | Read + Verify |
| `/demo-controls` | Fault Injection & Seed Reset | `PATCH /api/admin/simulator/{company}/faults`, `POST /api/admin/demo/reset` | Hidden / `403` | Hidden / `403` | **Allow** (non-prod only) |

### 3.2 Hard Admin Constraints
* **Zero PII:** Displays only pseudonymous `user_id` UUIDs, `correlation_id`, `fiduciary_slug`, `webhook_delivery_status`, HTTP status codes, and hash chains. Raw phone numbers, Aadhaar, PAN, and bank details never exist anywhere in `admin-web`.
* **Zero Citizen Consent Mutation:** No UI control or endpoint permits an admin/DPO/auditor to grant or withdraw consent on behalf of a citizen.
* **Accessibility Parity:** Uses the same WCAG 2.2 AA contrast tokens (`#142033`, `#F7F8FA`, `#1B439B`, `#0D6E4F`, `#9A4D00`, `#B42318`), keyboard focus rings, `>= 44x44px` action buttons (especially on DLQ Retry and Fault Toggle switches), and `Noto Sans` / `Noto Sans Devanagari` typography.

---

## 4. Cross-Screen Accessibility & Multilingual Verification Matrix

| Requirement | Standard | Verification Criteria Across Screens 1–4 |
|---|---|---|
| **Color Contrast** | WCAG 2.2 AA (1.4.3, 1.4.11) | Normal text `>= 4.5:1` (`5.39:1`–`16.35:1` verified); interactive borders & focus rings `>= 3.0:1` (`4.76:1` / `8.51:1`). |
| **Non-Color Indicators** | WCAG 1.4.1 | Every `Required`, `Optional`, `Legal Hold`, `Risk Flag`, `Webhook Status`, and `Verification` state uses **Icon + Text + Color**. |
| **Keyboard & Focus Order** | WCAG 2.1.1, 2.4.7, 2.4.11 | All flows operable via `Tab`, `Shift+Tab`, `Enter`, `Space`, `Escape`. Sticky header compensated via `scroll-margin-top: 112px`. Modals trap focus & restore focus on close. |
| **Target Size** | WCAG 2.5.8 (AA) & Ergonomics | Minimum `24x24px` enforced globally; primary buttons, switches, language tabs, and mobile nav items sized `>= 44x44px`. |
| **Single-Pointer Alternatives** | WCAG 2.5.7 | Screen 2 React Flow pan/zoom exposes button controls + list fallback; Screen 3 drag-drop exposes native `Choose File` button. |
| **Dynamic Announcements** | WCAG 4.1.3 | Filter counts, webhook ACK polling updates, copy-hash confirmation, and AI scanner progress announce in `aria-live="polite"`; errors use `role="alert"`. |
| **Accessible Auth** | WCAG 3.3.8 | Demo login requires no cognitive puzzle/password memorization; supports one-click entry. |
| **Multilingual Indian UX** | DPDP Sec 5(3)/6(3) + `multilingual-indian-ux` | `en`, `hi`, `mr` all LTR; `<html lang>` dynamically updated; `DD/MM/YYYY` dates; Indian numbering; Devanagari rendered at `+1px` optical scale & `1.65` line-height with flexible wrapping for `30%` text expansion. |
