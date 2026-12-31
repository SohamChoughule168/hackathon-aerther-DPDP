# DPDP Legal & Regulatory Research — Primary Source Verification

**Project:** AETHER '27 — Citizen-First DPDP Consent Manager ("UPI for Personal Data")
**Research Role:** `dpdp-researcher` (reproduced in Antigravity orchestration using `dpdp-domain-knowledge` skill)
**Verification Date:** 31 December 2026
**Document Status:** Phase 2 Primary-Source Regulatory Analysis

> [!CAUTION]
> **Critical Positioning & Disclaimer**
> 1. This document is **technical product research**, not a substitute for qualified legal counsel or an official regulatory opinion.
> 2. **AETHER '27 is a hackathon prototype and reference architecture, NOT a registered Consent Manager** under Section 6(9) of the DPDP Act, 2023 or Rule 4 of the DPDP Rules, 2025.
> 3. No registration application has been filed with the Data Protection Board of India (DPBI), nor does this prototype meet the ₹2 crore minimum net worth, Indian corporate incorporation, or independent platform certification conditions.
> 4. All enterprise integrations (**Reliance — Jio/Retail**, **BEST — Transit/Power**, **Tata — Neu/Power**) are **software simulators only**. A simulator webhook acknowledgement is NOT a legally binding enterprise confirmation or verified real-world erasure.

---

## 1. Primary Sources Consulted

| Instrument / Publication | Issuing Authority | Official Date | Citation / URL | Status as of 31 Dec 2026 |
|---|---|---|---|---|
| **The Digital Personal Data Protection Act, 2023** (Act No. 22 of 2023) | Parliament of India / Ministry of Law & Justice / MeitY | Assented 11 August 2023 | Official Gazette / India Code / [MeitY](https://www.meity.gov.in/) | Phased commencement via G.S.R. 843(E) |
| **Commencement Notification G.S.R. 843(E)** | Ministry of Electronics and Information Technology (MeitY) | 13 November 2025 | Gazette of India Extraordinary ([egazette.gov.in](https://egazette.gov.in/) / [MeitY](https://www.meity.gov.in/)) | Active; Phases 1 & 2 in force; Phase 3 pending (13 May 2027) |
| **Digital Personal Data Protection Rules, 2025 — G.S.R. 846(E)** | MeitY | 13 November 2025 (PIB release 14 Nov 2025) | Gazette of India Extraordinary ([egazette.gov.in](https://egazette.gov.in/) / [PIB](https://pib.gov.in/)) | Active per Rule 1(3) phased schedule |
| **DPDP Rules Corrigendum — G.S.R. 892(E)** | MeitY | 10 December 2025 (published 11 Dec 2025) | Gazette of India Extraordinary ([MeitY](https://www.meity.gov.in/)) | Active; clerical/typographical corrections to G.S.R. 846(E) |
| **Launch of DPBI Consent Manager Registration Portal** | MeitY / Data Protection Board of India (DPBI) | 13 November 2026 | PIB Press Release (Secretary Shri S. Krishnan); [dpbi.gov.in](https://dpbi.gov.in/) | Consent Manager online registration active |
| **Business Requirement Document (BRD) for Consent Management Systems** | MeitY / National e-Governance Division (NeGD) | 2025–2026 | Non-statutory reference specification (Code for Consent / NeGD) | Reference technical guidance only (not statute) |

*Note on Phase 1 Research Files:* Earlier workspace notes in `docs/research/` (e.g., `sources.md`, `dpdp-rules-2025.md`) flagged several items as "To verify" (Rule 4 commencement, May 2027 commencement, ₹2 crore net worth, and seven-year retention scope). This Phase 2 document resolves those verification items against the primary statutory structure and updates the product mapping accordingly.

---

## 2. Verified Commencement Timetable (G.S.R. 843(E) & DPDP Rules 2025, Rule 1)

| Phase | Effective Date | Provisions Brought into Force | Practical Impact on AETHER '27 (as of 31 Dec 2026) |
|---|---|---|---|
| **Phase 1: Institutional Setup** | **13 November 2025** | DPDP Act: Sections 1(2), 2, 18–26 (definitions, DPBI establishment & powers).<br>DPDP Rules 2025: Rules 1, 2, and 17–21. | DPBI formally constituted; definitions active. |
| **Phase 2: Consent Manager Framework** | **13 November 2026** *(1 year after notification)* | DPDP Act: Consent Manager registration & DPBI powers (Sec 6(9), Sec 27(1)(d)).<br>DPDP Rules 2025: **Rule 4** and **First Schedule (Parts A & B)**. | **Currently active as of Dec 2026.** DPBI portal (`dpbi.gov.in`) open for eligible corporate entities to apply for Consent Manager registration. |
| **Phase 3: Substantive Compliance** | **13 May 2027** *(18 months after notification)* | DPDP Act: Core fiduciary obligations, Data Principal rights, consent validity, breach reporting, penalties (Sec 3–17, 28–37, Schedule).<br>DPDP Rules 2025: Rules 3, 5–16, 22, and 23. | **Not yet enforceable in Dec 2026.** Enterprise Data Fiduciaries are in transition/preparation toward May 2027 enforcement. |

> [!IMPORTANT]
> **Blueprint Date Verification:** The project's build window (January 2027) sits directly between **Phase 2** (Consent Manager registration active since 13 Nov 2026) and **Phase 3** (substantive fiduciary compliance commencing 13 May 2027). The prototype demonstrates the citizen experience ahead of full Phase 3 enforcement without claiming legal compliance or DPBI registration.

---

## 3. Statutory Deep-Dive: Core Sections & Rules

### 3.1 Notice and Language Accessibility — DPDP Act Sections 5 & 6(3), DPDP Rules Rule 3
* **Section 5(1) & Rule 3:** Every consent request must be accompanied or preceded by an independent, clear, plain-language notice specifying (a) itemized personal data collected and specified purpose, (b) manner of exercising rights (especially withdrawal and erasure), and (c) manner of filing a complaint with the DPBI.
* **Section 5(3) & Section 6(3):** The Data Fiduciary must give the Data Principal the option to access both the notice and the consent request in **English or any language listed in the Eighth Schedule of the Constitution of India** (22 languages), and provide contact details of a Data Protection Officer (DPO) or authorized representative.
* **Prototype Alignment & Limitation:** AETHER '27 demonstrates **English, Hindi, and Marathi** (3 of the 23 English + Eighth Schedule languages). Production commercialization would require all 22 Eighth Schedule languages for full statutory coverage.

### 3.2 Consent Validity & Withdrawal — DPDP Act Sections 6(1)–6(6)
* **Section 6(1):** Consent must be **free, specific, informed, unconditional, and unambiguous**, given through a **clear affirmative action**, and limited strictly to personal data necessary for the specified purpose. Bundled consent and pre-ticked checkboxes violate Section 6(1).
* **Section 6(2):** Any term of consent infringing the Act or rules is **invalid to the extent of infringement**.
* **Section 6(4):** A Data Principal has the right to **withdraw consent at any time**, with the **ease of withdrawing comparable to the ease of giving consent**.
* **Section 6(5):** Consequences of withdrawal are borne by the Data Principal; withdrawal **does not affect the lawfulness of processing** conducted before withdrawal.
* **Section 6(6):** Upon withdrawal, the Data Fiduciary must, within a reasonable time, **cease** (and cause its Data Processors to cease) processing, unless processing without consent is required or authorized by law.

### 3.2B Certain Legitimate Uses vs. Consent — DPDP Act Section 7 & Section 7(a) Non-Consent
* **Section 7 (Non-Consent Grounds):** Processing is lawful without Section 6 consent ONLY under specific statutory legitimate uses under Section 4(1)(b) & Section 7, including:
  * **Section 7(a):** *"for the specified purpose for which the Data Principal has voluntarily provided her personal data to the Data Fiduciary, and in respect of which she has not indicated to the Data Fiduciary that she does not consent to the use of her personal data."*
  * **Section 7(d)–(e):** Fulfilling legal disclosure obligations to the State/instrumentalities or complying with judicial decrees/orders/statutory legal duties.
  * **Section 7(i):** Employment-related purposes or safeguarding employer confidentiality/liabilities.
* **Architectural Impact (`processing_basis`, `service_criticality`, `retention_constraint` Separation — ADR-014):** Under DPDP Act Section 4, legal processing grounds are strictly **`CONSENT`** (Sec 6) or **`LEGITIMATE_USE`** (Sec 7, with explicit `legitimate_use_subground`). Service criticality (`ESSENTIAL_FOR_SERVICE` vs `OPTIONAL`) and post-collection retention constraints (`STATUTORY_RETENTION_HOLD` vs `NONE_BEYOND_RULE4_AUDIT`) are strictly separated orthogonal attributes—never misclassified as independent processing grounds. Crucially, under **Section 7(a)** (`SEC_7A_VOLUNTARY`), a citizen is NOT blocked from objecting merely because the basis is `LEGITIMATE_USE`: they execute a distinct cessation action (**`INDICATE_NON_CONSENT`** / `REQUEST_CESSATION`) to indicate non-consent and halt Sec 7(a) processing (distinct from Sec 6 `WITHDRAW`), whereas non-discretionary Sec 7(b)–(j) statutory obligations (`SEC_7E_LEGAL_DUTY`, etc.) cannot be unilaterally stopped via toggle (`422 NON_DISCRETIONARY_STATUTORY_GROUND`).

### 3.3 Consent Managers — DPDP Act Sections 6(7)–6(10)
* **Section 6(7):** *"The Data Principal may give, manage, review or withdraw her consent to the Data Fiduciary through a Consent Manager."*
* **Section 6(8):** *"The Consent Manager shall be accountable to the Data Principal and shall act on her behalf in such manner and subject to such obligations as may be prescribed."*
* **Section 6(9):** *"Every Consent Manager shall be registered with the Board in such manner and subject to such technical, operational, financial and other conditions as may be prescribed."*
* **Section 6(10):** In any proceeding where consent is the basis of processing, the **burden of proof** lies on the **Data Fiduciary** to prove notice was given and valid consent was obtained.

### 3.4 Rule 4 & First Schedule — Registration Conditions (Part A) & Obligations (Part B)

#### Part A — Eligibility & Registration Conditions (Registration Prerequisites)
1. **Indian Incorporation:** Applicant must be a company incorporated in India.
2. **Minimum Net Worth:** Net worth of **not less than ₹2 crore** (two crore rupees), supported by Chartered Accountant certification.
3. **Capacity & Governance:** Sufficient technical, operational, and financial capacity; integrity and reputation of directors/key managerial personnel.
4. **Constitutional Safeguards (MoA/AoA):** Memorandum and Articles of Association must embed adherence to conflict-of-interest obligations (Items 9 and 10 of Part B) and prohibit amendment without prior DPBI approval.
5. **Independent Platform Certification:** Independent certification verifying that the interoperable platform conforms to data protection standards and assurance frameworks published by the Board, with appropriate technical and organizational safeguards.

#### Part B — Ongoing Operational Obligations (13 Items)
* **Item 1:** Provide an interoperable platform enabling Data Principals to give, manage, review, and withdraw consent across onboarded Data Fiduciaries.
* **Item 2 (Data-Blindness Mandate):** *"The Consent Manager shall ensure that the manner of making available the personal data or its sharing is such that the contents thereof are not readable by it."*
* **Item 3 (Platform Record Scope):** Maintain on its platform a record of:
  * *(a)* Consents given, denied, or withdrawn by the Data Principal;
  * *(b)* Notices preceding or accompanying requests for consent; and
  * *(c)* Sharing of personal data with a transferee Data Fiduciary.
* **Item 4 (Access, Machine-Readable Export & Seven-Year Retention):**
  * *(a)* Give the Data Principal access to such records;
  * *(b)* On request, provide the record information in **machine-readable form**; and
  * *(c)* **Maintain such record for at least seven years**, or longer as agreed with the Data Principal or required by law.
* **Item 5:** Maintain a website, mobile app, or both as the user-facing interface.
* **Item 6:** **No sub-contracting or assignment** of core Consent Manager obligations to third parties.
* **Item 7:** Implement reasonable security safeguards to prevent personal data breaches.
* **Item 8:** Act in a strict **fiduciary capacity** toward the Data Principal.
* **Items 9–10:** Strictly avoid conflicts of interest with Data Fiduciaries (including directors, KMPs, and senior management holding beneficial ownership, employment, directorships, or material pecuniary relationships with Data Fiduciaries).
* **Item 11:** Publicly disclose promoters, directors, KMPs, and shareholders holding >2% equity.
* **Item 12:** Maintain internal/external audit mechanisms reporting periodically to DPBI.
* **Item 13:** Obtain prior DPBI approval before any transfer of control (sale, merger, etc.).

### 3.5 Erasure vs. Legal Retention — DPDP Act Section 8(7) & DPDP Rules Rule 8 / Rule 6
* **Section 8(7):** A Data Fiduciary must erase personal data (and cause processors to erase it) upon **withdrawal of consent** OR when it is reasonable to assume the **specified purpose is no longer served**, **UNLESS retention is necessary for compliance with any law for the time being in force**.
* **Rule 8(1)–(2) & Third Schedule:** Defines inactivity-based deemed purpose completion (e.g., 3 years for prescribed large platforms such as e-commerce/social/gaming thresholds) with mandatory **48-hour advance warning** before erasure.
* **Rule 8(3) & Rule 6(1)(e):** Mandates Data Fiduciaries retain personal data, traffic data, and processing/security access logs for a **minimum of 1 year** from processing for security/breach investigation, after which they must be erased unless another law requires longer retention.

### 3.6 Statutory Penalties — Section 33 & The Schedule (Context Only)
* Up to **₹250 crore**: Failure to take reasonable security safeguards against personal data breach (Sec 8(5)).
* Up to **₹200 crore**: Failure to notify DPBI/principals of breach (Sec 8(6)) or breach of children's data obligations (Sec 9).
* Up to **₹150 crore**: Breach of Significant Data Fiduciary obligations (Sec 10).
* Up to **₹50 crore**: General/residuary breaches of the Act or Rules.

---

## 4. Challenging the Blueprint's "Seven-Year Audit Retention" Assumption

> [!WARNING]
> **Critical Correction to Naive Blueprint Interpretation**
> The team blueprint references a "seven-year audit retention" requirement. **It is legally and architecturally incorrect to assume that all personal data or raw user payloads must be stored for seven years.**

| Data Category | Applicable Legal Rule | Retention Rule | Stored by Whom? | AETHER '27 Implementation |
|---|---|---|---|---|
| **Consent artefacts (given, denied, withdrawn, Sec 7(a) non-consent), retrievable versioned notices & sharing logs** | **First Schedule, Part B, Items 3(a)–(c) & 4(c)** | **Minimum 7 years** (or longer if agreed/required by law) | **Consent Manager** | `audit_events` (`CONSENT_GRANTED`, `CONSENT_DENIED`, `WITHDRAWAL_*`, `SEC7A_NON_CONSENT_INDICATED`, `DATA_SHARING_RECORDED`), immutable versioned **`consent_notices`** (retrievable via `GET /api/notices/{notice_version_id}` and embedded in exports alongside `notice_snapshot_hash`), `sharing_metadata`, `consent_receipts`, and `audit_hash_roots` carry `retention_until = created_at + 7 years`. |
| **Raw underlying personal data (Aadhaar, PAN, bank statements, GPS history, billing payloads)** | **First Schedule, Part B, Item 2 (Data-Blind)** + **Sec 6(1) Data Minimization** | **NEVER readable or stored by Consent Manager (0 days)** | Held only by Data Fiduciary (if lawful) | Strictly prohibited from Consent Manager DB, logs, AI prompts, and exports. Transiently scrubbed in-memory if present in AI notice screenshots. |
| **Fiduciary processing & security access logs** | **DPDP Rules Rule 8(3) & Rule 6(1)(e)** | **Minimum 1 year** from processing, then erase unless overriding law applies | **Data Fiduciary** (Simulator) | Simulator models `ACTIVE -> PAUSED -> DELETED` (with explicit 1-year log / statutory hold flags). |
| **Fiduciary operational records under sectoral law (e.g., electricity billing, telecom KYC, tax invoices)** | **DPDP Act Section 8(7) Proviso** + sectoral statutes (Income Tax Act, DoT/TRAI, Electricity Act) | Specific statutory duration (e.g., 5–8 years depending on sector) | **Data Fiduciary** (Simulator) | Represented via `LEGAL_HOLD` purpose classification with explicit `legal_hold_basis` and `legal_hold_expires_at`, NOT as a blanket excuse to retain marketing data. |

---

## 5. Regulatory Traceability Mapping

| Legal Provision | Classification | Product Requirement | Technical Control | Evidence Generated | Remaining Prototype Limitation |
|---|---|---|---|---|---|
| **Sec 5(1), Sec 6(3), Rule 3** | Statutory (effective May 2027) | Standalone clear notice, DPO contact, EN + regional language options | Per-purpose plain-language 3-bullet summaries in EN/HI/MR; AI notice scanner flagging missing withdrawal/unclear purpose | `consent_purposes.notice_summary_i18n`, `user_consents.notice_snapshot`, AI scan report | Covers 3 languages (EN/HI/MR), not all 22 Eighth Schedule languages; DPO contacts are simulator fixtures |
| **Sec 6(1)–(2)** | Statutory (effective May 2027) | Free, specific, unbundled consent; detect pre-ticked/bundled dark patterns | Granular per-purpose toggle controls; mandatory vs optional UI separation; Gemini detector for `pre_ticked` & `bundled_consent` | `consent_purposes.is_mandatory`, `user_consents.status`, structured AI risk flags | AI detector is probabilistic screening only; requires human review |
| **Sec 6(4)–(6), Sec 7, Sec 7(a)** | Statutory (effective May 2027) | Distinct Sec 6 one-tap withdrawal vs Sec 7(a) indication of non-consent / cessation (`INDICATE_NON_CONSENT`); separate legal basis, service criticality, and retention constraint | Orthogonal `processing_basis` (`CONSENT`, `LEGITIMATE_USE` + subground), `service_criticality` (`ESSENTIAL_FOR_SERVICE`/`OPTIONAL`), and `retention_constraint` (`STATUTORY_RETENTION_HOLD`/`NONE_BEYOND_RULE4_AUDIT`); Sec 6 `WITHDRAW` applies to `CONSENT`; Sec 7(a) `INDICATE_NON_CONSENT` halts voluntary `SEC_7A_VOLUNTARY` use; non-discretionary Sec 7(b)-(j) returns `422` | Immutable `audit_events` (`WITHDRAWAL_*`, `SEC7A_NON_CONSENT_INDICATED`, `CESSATION_ACKNOWLEDGED`, `PROCESSING_STOPPED`), signed ACK | Simulator cessation is mock state change (`PAUSED`), not real enterprise pipeline cutoff |
| **Sec 6(7)–(8), First Sch Part B Item 1 & 8** | Statutory + Registration Obligation (active Nov 2026) | Citizen-first interoperable control acting solely on citizen's behalf | Unified dashboard across Reliance, BEST, Tata; AI scanner never auto-mutates consents | Centralized `user_consents` ledger + explicit confirmation modal | Interoperability uses project-defined webhook contract, not yet certified against official DPBI schema |
| **Sec 6(9), First Sch Part A** | Registration Condition (active Nov 2026) | Honest regulatory disclosure | Prominent prototype disclaimer banner in Citizen & Admin UIs and docs | Non-claims test assertions + UI disclosure badge | **NOT registered** with DPBI; no ₹2 Cr net worth, Indian company incorporation, or independent audit certificate |
| **First Sch Part B Item 2** | Registration Obligation (active Nov 2026) | Data-blind architecture | Random UUIDv4 `users.id`, keyed HMAC-SHA-256 `phone_hash`, zero Aadhaar/PAN/bank/GPS persistence, PII scrubber before Gemini | `DATA_DICTIONARY.md` sensitivity matrix, PII leak negative tests | Keyed phone hash carries low-entropy residual re-identification risk if HMAC pepper key leaks (documented in `PRIVACY_DATA_MAP.md`) |
| **First Sch Part B Items 3 & 4** | Registration Obligation (active Nov 2026) | Chronological 7-yr record of consents given/denied/withdrawn, **full retrievable notices**, and sharing; machine-readable export; tamper-evident anchoring | `audit_events` (`CONSENT_GRANTED`, `CONSENT_DENIED`, `WITHDRAWAL_*`, `DATA_SHARING_RECORDED`), immutable versioned **`consent_notices`** (`notice_version_id` + `notice_snapshot_hash`), per-user SHA-256 chain + independent signed `audit_hash_roots`, `GET /api/audit/export/{user_id}` JSON/ReportLab PDF & `/api/notices/{id}` | Tamper-evident `event_hash` chain, full retrievable 7-yr notice records, anchored `audit_hash_roots` checkpoint, Ed25519 receipt | Prototype uses project signing keys and local/demo root checkpoints (real external WORM integration not active), not an accredited Indian CCA DSC |
| **Sec 8(7), Rule 8(1)–(3)** | Statutory (effective May 2027) | Distinguish withdrawal from erasure; separate legal retention holds | Separate `POST /api/consents/delete-request` flow; `LEGAL_HOLD` metadata (`legal_hold_reason`, `legal_hold_expires_at`); simulator `ACTIVE -> PAUSED -> DELETED` | Distinct `deletion_status` & `retention_status` values; `BLOCKED_BY_LEGAL_HOLD` audit event | Legal hold reasons on seeded companies are illustrative demonstrations, not verified company legal determinations |
| **First Sch Part B Items 6, 7, 9–13** | Registration Obligation / Governance | Security safeguards, zero conflict of interest, auditability | HMAC-SHA-256 webhooks, replay cache, idempotency, separate Admin RBAC console, audit export | Security controls matrix, RBAC tests | Commercial governance (MoA/AoA clauses, >2% shareholder disclosure, external DPBI audit filings) out of hackathon scope |
| **MeitY / NeGD BRD** | Non-Statutory Reference Architecture | Consent artefact metadata & 5-stage lifecycle UX | Consent artefact fields (`purpose_code`, `notice_snapshot`, `receipt_id`, timestamps) aligned with interoperable CMS concepts | OpenAPI schema + JSON export structure | Hackathon schema simplified around the 5 blueprint tables |

---

## 6. Explicit Boundary: Hackathon Prototype vs. Registered Consent Manager

| Dimension | Hackathon Prototype (AETHER '27) | Registered Consent Manager (DPDP Rules 2025) |
|---|---|---|
| **Legal Entity & Capital** | Student/team hackathon software prototype | Company incorporated in India with minimum **₹2 crore net worth** (CA-certified) |
| **DPBI Registration (`dpbi.gov.in`)** | **Unregistered** | Formally approved and published on DPBI registry under Rule 4(2) |
| **Technical Certification** | Internal security review & automated Pytest/Playwright suite | Independent third-party technical & assurance certification per DPBI standards (First Schedule Part A Item 9) |
| **Fiduciary Integrations** | Three local FastAPI **simulators** (Reliance, BEST, Tata) | Live production onboarding with Data Fiduciaries conforming to DPBI interoperable API specifications |
| **Deletion Guarantee** | Simulated `PAUSED` / `DELETED` state transitions via mock ACK | Legally enforceable cessation (Sec 6(6)) and erasure (Sec 8(7)) across production Data Fiduciaries & Data Processors |
| **Language Coverage** | English, Hindi, Marathi (3 languages) | English + all **22 Eighth Schedule** Indian languages for statutory notices/consents |
| **Governance & Audits** | Read-only supporting admin/auditor console for demo telemetry | MoA/AoA lock-in, KMP conflict-of-interest walls, >2% shareholding disclosures, periodic external audits submitted to DPBI |
