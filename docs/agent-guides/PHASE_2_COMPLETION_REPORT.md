# AETHER '27 — Phase 2 & 2.1 Hardening Completion Report & Exit Gate

**Project:** Citizen-First DPDP Consent Manager — Unified Privacy Control & "UPI for Personal Data"
**Phase:** Phase 2 & Phase 2.1 Hardening Pass — Architecture, Regulatory Research & Product Specification
**Completion Date:** 31 December 2026
**Orchestrator:** Antigravity Principal Solution Architect / Technical Product Lead

---

## 1. Phase 2 / 2.1 Completion & Phase 3 Readiness Verdict

**VERDICT: PHASE 2.1 HARDENING COMPLETE — CONDITIONALLY READY FOR PHASE 3 IMPLEMENTATION (PENDING SOURCE PDF COPY TO `docs/blueprint/` BEFORE REQUIREMENTS FREEZE)**

* **Cross-Document Hardening Verified:** All six Phase 2.1 architectural hardening items (`processing_basis` scoping, explicit 5-state consent/deletion/retention separation, Rule 4 7-year completeness + `audit_hash_roots` anchoring, directional outbound/inbound `kid` webhook keys & compromise runbook, fail-closed AI document privacy gates, and non-regulatory **Illustrative Privacy Exposure Index**) have been applied consistently across all impacted Phase 2 deliverables and validated via automated cross-document audits.
* **Single Remaining Pre-Freeze Prerequisite:** `Citizen-First DPDP Consent Manager — Team Blueprint (Aether' 27).pdf` is **still missing from the repository** (`docs/blueprint/` does not exist yet). Direct visual/textual comparison against the original 12-page team PDF remains pending until the PDF is copied into `docs/blueprint/` prior to final requirements freeze.
* **Scope Discipline Verified:** Zero application source code (`apps/*`, `services/*`, `packages/*` remain empty directories), zero database migrations, zero package installations, zero global config changes, and existing Git commits (`b1aae82`, `8ce7439`, `e8674e6`, `a9afc0c`) preserved completely intact.
* **Independent Audit & Reconciliation Completed:** Independent read-only security audit (`F-01`–`F-12`), QA reconciliation, and Phase 2.1 hardening are fully integrated across the specs.
* **Honesty & Non-Claims Guard:** AETHER '27 remains a **pre-implementation hackathon prototype specification**, NOT a registered Consent Manager, NOT DPBI-certified, and NOT security-certified until Phase 3 runtime code passes all 26 Security Acceptance Gates (`GATE-01`..`GATE-26`) and `AC-01`..`AC-12` / `NEG-01`..`NEG-24`.

### 1.1 Phase 2.1 Six-Item Hardening Matrix

| Item | Requirement | Reconciled Specifications & Artifacts |
|---|---|---|
| **1. `processing_basis` Model** | Distinguish `CONSENT`, `LEGITIMATE_USE` (DPDP Sec 7), `MANDATORY_SERVICE`, `STATUTORY_RETENTION`; withdrawal/denial affects `CONSENT` only | `DPDP_LEGAL_RESEARCH.md` (Sec 3.2B), `DECISION_LOG.md` (`ADR-014`), `ERD.md`, `DATA_DICTIONARY.md`, `COMPONENT_DESIGN.md`, `API_CONTRACTS.md` (`422 INVALID_PROCESSING_BASIS_FOR_WITHDRAWAL`), `openapi.yaml` (`ProcessingBasis`), `SCREEN_SPECIFICATIONS.md`, `ACCEPTANCE_CRITERIA.md` (`AC-02`, `AC-11`, `NEG-21`), `SECURITY_CONTROLS.md` (`GATE-23`) |
| **2. Five-State Lifecycle Separation** | Keep withdrawal, processing cessation, deletion request, deletion confirmation & legal retention distinct everywhere | `COMPONENT_DESIGN.md`, `DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md` (Sec 2 & Sec 6), `ERD.md`, `DATA_DICTIONARY.md`, `PRODUCT_REQUIREMENTS.md`, `SCREEN_SPECIFICATIONS.md`, `USER_JOURNEYS.md`, `ACCEPTANCE_CRITERIA.md` (`AC-03`, `AC-05`, `AC-11`) |
| **3. Rule 4 7-Year Completeness & Independent Anchoring** | Capture consents given/denied (`CONSENT_DENIED`)/withdrawn, preceding notices (`notice_snapshot_hash`), non-PII `sharing_metadata`, plus independent `audit_hash_roots` anchoring & verification | `DPDP_LEGAL_RESEARCH.md`, `DECISION_LOG.md` (`ADR-011`, `ADR-016`), `ERD.md` (`audit_hash_roots`), `DATA_DICTIONARY.md`, `API_CONTRACTS.md` & `openapi.yaml` (`/api/audit/roots/{user_id}`, `anchor_verified`, `anchor_proof`), `SCREEN_SPECIFICATIONS.md`, `ACCEPTANCE_CRITERIA.md` (`AC-06`, `AC-07`, `NEG-24`), `SECURITY_CONTROLS.md` (`GATE-25`) |
| **4. Directional Webhook Keys, `kid`, Rotation & Compromise Runbook** | Separate outbound/inbound & per-fiduciary HMAC keys, `X-Webhook-Key-Id`, `ACTIVE -> VERIFY_ONLY_GRACE -> REVOKED`, `401 KEY_REVOKED`, compromise handling | `DECISION_LOG.md` (`ADR-015`), `ERD.md` (`webhook_key_states`), `DATA_DICTIONARY.md`, `COMPONENT_DESIGN.md`, `PHASE_2_ARCHITECTURE.md`, `API_CONTRACTS.md` & `openapi.yaml` (`/api/admin/webhooks/keys/*`, `WebhookKeyIdHeader`), `THREAT_MODEL.md` (`TM-06`), `SECURITY_CONTROLS.md` (`GATE-24`), `ACCEPTANCE_CRITERIA.md` (`AC-04`, `AC-05`, `NEG-22`) |
| **5. Fail-Closed AI Privacy Controls** | External Gemini calls fail closed when PII/OCR masking fails or provider DPA/ZDR requirements are unmet; preserve synthetic-only restrictions | `AI_DOCUMENT_INTELLIGENCE_SPEC.md`, `DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md` (Sec 5), `DECISION_LOG.md` (`ADR-010`), `PHASE_2_ARCHITECTURE.md` (`AI_DPA_VERIFIED`), `API_CONTRACTS.md` (`503 AI_PRIVACY_GUARD_UNAVAILABLE`, `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`), `PRIVACY_DATA_MAP.md`, `THREAT_MODEL.md` (`TM-05`, `TM-13`), `SECURITY_CONTROLS.md` (`GATE-20`, `GATE-26`), `ACCEPTANCE_CRITERIA.md` (`NEG-23`) |
| **6. Illustrative Privacy Exposure Index** | Rename privacy score to non-regulatory bounded `[0, 100]` `Privacy Exposure Index` (`LOWER_IS_LESS_EXPOSURE`; `28 -> 16`, inverse of `72 -> 84` blueprint sample) | `DECISION_LOG.md` (`ADR-006`), `PRODUCT_REQUIREMENTS.md` (Sec 5), `SCREEN_SPECIFICATIONS.md`, `USER_JOURNEYS.md`, `THREE_MINUTE_DEMO_STORYBOARD.md`, `API_CONTRACTS.md`, `openapi.yaml` (`PrivacyExposureIndex`), `ACCEPTANCE_CRITERIA.md` (`AC-01`, `AC-03`, `AC-12`) |

---

## 2. Orchestration Transparency: Actual Tools, Subagents & Skills Invoked

Because OpenCode-specific agent definitions in `.opencode/agents/*.md` cannot run natively inside the Antigravity runtime, we did **not** pretend OpenCode profiles ran. Instead, we read all 9 `.opencode/agents/*.md` briefs, all 9 `.agents/rules/*.md` files, and all 18 `.agents/skills/*/SKILL.md` files, then used Antigravity's native `define_subagent` / `invoke_subagent` and `search_web` tools cleanly:

| Role / Workstream | Actual Execution Mechanism Used | Deliverables Produced / Reviewed |
|---|---|---|
| **Principal Architect, Backend, Legal Researcher, DevOps, Storyboard** (`aether-architect`, `dpdp-researcher`, `backend-engineer`, `admin-console-engineer`, `devops-engineer`) | Primary Antigravity orchestrator + `search_web` primary-source legal research | `DPDP_LEGAL_RESEARCH.md`, `DECISION_LOG.md`, `PRODUCT_REQUIREMENTS.md`, `SYSTEM_CONTEXT.md`, `PHASE_2_ARCHITECTURE.md`, `COMPONENT_DESIGN.md`, `DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md`, `ERD.md`, `DATA_DICTIONARY.md`, `API_CONTRACTS.md`, `openapi.yaml`, `IMPLEMENTATION_ROADMAP.md`, `THREE_MINUTE_DEMO_STORYBOARD.md`, `PRIVACY_DATA_MAP.md`, `THREAT_MODEL.md`, `SECURITY_CONTROLS.md`, `PHASE_2_COMPLETION_REPORT.md` |
| **Frontend & UX Specialist** (`aether-frontend-ux` subagent, `EnableWriteTools: true`) | Antigravity `invoke_subagent` following `.agents/skills/frontend-design`, `accessibility`, `multilingual-indian-ux`, `vercel-react-best-practices` | [SCREEN_SPECIFICATIONS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/SCREEN_SPECIFICATIONS.md), [USER_JOURNEYS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/USER_JOURNEYS.md) |
| **AI Document Intelligence Specialist** (`aether-ai-spec` subagent, `EnableWriteTools: true`) | Antigravity `invoke_subagent` following `gemini-privacy-notice-analysis`, `ai-application-security`, `prompt-injection-testing` | [AI_DOCUMENT_INTELLIGENCE_SPEC.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/ai/AI_DOCUMENT_INTELLIGENCE_SPEC.md) |
| **QA Engineer Specialist** (`aether-qa-spec` subagent, `EnableWriteTools: true`) | Antigravity `invoke_subagent` following `playwright-best-practices`, `fiduciary-simulator-testing`, `accessibility`, `prompt-injection-testing` | [ACCEPTANCE_CRITERIA.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/ACCEPTANCE_CRITERIA.md) |
| **Independent Privacy & Security Reviewer** (`aether-security-reviewer` subagent, **`EnableWriteTools: false` strictly read-only**) | Antigravity `invoke_subagent` following all 6 security skills (`security-audit`, `api-security-review`, `database-security-review`, `multi-agent-threat-model`, `prompt-injection-testing`, `ai-application-security`) & 9 rules | Read-only audit report producing `F-01`..`F-12`, 16-domain Threat Model, CSA MAESTRO 7-layer analysis, and `GATE-01`..`GATE-22` (later expanded to `GATE-26` in Phase 2.1; synthesized into `docs/security/*` and reconciled across specs) |

---

## 3. Complete Phase 2 Deliverable Inventory (21 Deliverables)

All Phase 1 preparation files remain untouched on disk; all 21 Phase 2 / 2.1 specifications reside cleanly under `docs/`:

| # | Deliverable Path | Primary Role | Purpose |
|---|---|---|---|
| 1 | [PRODUCT_REQUIREMENTS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/PRODUCT_REQUIREMENTS.md) | Product Lead | Vision, personas, 4 citizen MVP screens, deterministic illustrative `Privacy Exposure Index` (`28/100` -> `16/100`), `processing_basis`, supporting admin scope, NFRs |
| 2 | [SCREEN_SPECIFICATIONS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/SCREEN_SPECIFICATIONS.md) | Frontend UX | Design tokens (WCAG 2.2 AA contrast), Noto Sans + Devanagari typography, desktop/mobile wireframes, React Flow + list fallback, `processing_basis` + 5-state badges, EN/HI/MR UI specs |
| 3 | [USER_JOURNEYS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/USER_JOURNEYS.md) | Frontend UX | `UJ-01`..`UJ-08C` step-by-step journeys including legal-hold denial, `CONSENT`-only withdrawal, Hindi/Marathi AI screening, directional `kid` webhooks, auditor DLQ/key retry, and failure recovery |
| 4 | [ACCEPTANCE_CRITERIA.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/product/ACCEPTANCE_CRITERIA.md) | QA Engineer | Test pyramid, CI gates, synthetic test-data policy, `AC-01`..`AC-12` + `NEG-01`..`NEG-24` with measurable pass/fail thresholds & traceability |
| 5 | [PHASE_2_ARCHITECTURE.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/PHASE_2_ARCHITECTURE.md) | Architect / DevOps | Service topology (with Redis 7), tech stack justifications, PostgreSQL vs SQLite trade-off analysis, deployment & hardened env var boundaries (`WEBHOOK_OUTBOUND_KEYS_*`, `WEBHOOK_INBOUND_KEYS_*`, `AI_DPA_VERIFIED`, `AUDIT_ANCHOR_WORM_URI`) |
| 6 | [SYSTEM_CONTEXT.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/SYSTEM_CONTEXT.md) | Architect | C4 system context diagram, actor boundaries, and hardened trust boundaries `TB-1`..`TB-5` |
| 7 | [COMPONENT_DESIGN.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/COMPONENT_DESIGN.md) | Architect / Backend / Admin | Monorepo module structure, `processing_basis` + 5-dimension consent lifecycle & deletion state machines, directional `kid` simulator verification, Admin RBAC |
| 8 | [DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md) | Architect / Backend | 6 Mermaid diagrams: Data-blind flow, directional `kid` withdrawal + ACK, `503` retry + idempotency, replay/tamper reject, fail-closed RAM-only AI scan, 5-state legal-hold vs deletion |
| 9 | [ERD.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/ERD.md) | Architect / Backend | Complete ER diagram preserving 5 core tables + 6 Phase 2/2.1 extensions (`consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`, `audit_hash_roots`, `webhook_key_states`) + isolated `simulator` schema, per-user hash-chain indexing, `aether_app` trigger hardening |
| 10 | [DECISION_LOG.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/architecture/DECISION_LOG.md) | Architect | `ADR-001` through `ADR-016` documenting every architectural, security, Phase 1->2, and Phase 2.1 hardening choice |
| 11 | [DATA_DICTIONARY.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/data/DATA_DICTIONARY.md) | Backend / Architect | Column-by-column specification, PostgreSQL types, constraints (`processing_basis`, `CONSENT_DENIED`, `DATA_SHARING_RECORDED`), sensitivity classes, PII prohibitions, and 11 `public` + 2 `simulator` table definitions |
| 12 | [API_CONTRACTS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/API_CONTRACTS.md) | Backend / Admin | Complete REST contracts for all 6 blueprint routes + supporting citizen, anchor-root, key rotation/revocation, callback, simulator, and admin routes, CSRF/CORS, rate limits |
| 13 | [openapi.yaml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/api/openapi.yaml) | Backend | Machine-readable OpenAPI 3.1.0 specification covering all citizen, webhook, simulator, key lifecycle, anchor-root, and supporting admin paths & schemas |
| 14 | [PRIVACY_DATA_MAP.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/security/PRIVACY_DATA_MAP.md) | Security / Architect | Identifier strategy (`phone_hash`, `pairwise_subject_id`), 10-sink PII exposure trace, residual re-identification risk, fail-closed AI rules, and retention/purge schedule |
| 15 | [THREAT_MODEL.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/security/THREAT_MODEL.md) | Security (Read-Only Audit) | Complete 16-domain Threat Model (`TM-01`..`TM-16`) + CSA MAESTRO 7-layer (`L1`..`L7`) assessment |
| 16 | [SECURITY_CONTROLS.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/security/SECURITY_CONTROLS.md) | Security / Architect | Reconciled technical controls closing `F-01`..`F-12` & Phase 2.1 hardening + 26 measurable Phase 3 Security Acceptance Gates (`GATE-01`..`GATE-26`) |
| 17 | [AI_DOCUMENT_INTELLIGENCE_SPEC.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/ai/AI_DOCUMENT_INTELLIGENCE_SPEC.md) | AI Specialist | Gemini multimodal pipeline, RAM-only streaming, fail-closed PII/OCR & provider DPA gates (`503 AI_PRIVACY_GUARD_UNAVAILABLE` / `AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`), Arcanum prompt-injection defenses, structured schema, human-review gate |
| 18 | [DPDP_LEGAL_RESEARCH.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/research/DPDP_LEGAL_RESEARCH.md) | DPDP Researcher | Primary-source legal research (DPDP Act 2023 Sec 5–8 incl. Sec 7 legitimate uses, G.S.R. 843(E), G.S.R. 846(E), G.S.R. 892(E), Nov 13 2026 DPBI portal launch, Rule 4 7-yr vs 1-yr distinction) |
| 19 | [IMPLEMENTATION_ROADMAP.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/roadmap/IMPLEMENTATION_ROADMAP.md) | Architect / DevOps | Jan 4–29, 2027 4-week plan, pre-freeze PDF gate, critical path, earliest E2E working demo milestones (`Jan 10` API / `Jan 17` UI `28 -> 16`) |
| 20 | [THREE_MINUTE_DEMO_STORYBOARD.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/demo/THREE_MINUTE_DEMO_STORYBOARD.md) | Product / Architect | Segment-by-segment `0:00–3:00` storyboard mapping UI -> API -> DB -> Simulator -> Judge narrative (`28 -> 16` exposure, `processing_basis`, `audit_hash_roots`) |
| 21 | [PHASE_2_COMPLETION_REPORT.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/agent-guides/PHASE_2_COMPLETION_REPORT.md) | Orchestrator | This Phase 2 / 2.1 Exit Gate & Phase 3 Readiness report |

---

## 4. Key Architecture Decisions & Reconciliations Summary

* **Blueprint Core Preservation & Hardening Extensions (`ADR-001`, `ADR-002`, `ADR-014`–`ADR-016`):** Preserved the 5 blueprint tables (`users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events`) + 6 justified extensions (`consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`, `audit_hash_roots`, `webhook_key_states`) + isolated `simulator` schema, plus all 6 mandatory blueprint endpoints and supporting operational routes in `openapi.yaml`.
* **Data-Blindness & Keyed Hashing (`ADR-003`, `ADR-010`, `F-01`, `F-05`–`F-07`):** Upgraded phone hashing to keyed `HMAC-SHA-256` with `PHONE_PEPPER_KEY_V*` + E.164 normalization, added `PAIRWISE_SUBJECT_KEY`, replaced free-text `citizen_reason` with enum `reason_code`, replaced Starlette `UploadFile` (>1 MB `/tmp` spool) with bounded `request.stream()` in RAM, and hardened AI privacy controls to fail closed (`503 AI_PRIVACY_GUARD_UNAVAILABLE` & `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`).
* **`processing_basis`, Consent vs. Deletion vs. Legal Hold (`ADR-004`, `ADR-013`, `ADR-014`):** Modeled explicit legal ground `processing_basis` (`CONSENT`, `LEGITIMATE_USE`, `MANDATORY_SERVICE`, `STATUTORY_RETENTION`) scoping withdrawal/denial strictly to `CONSENT` (`422 INVALID_PROCESSING_BASIS_FOR_WITHDRAWAL`), separated 5 orthogonal lifecycle states across API/DB/simulator/UI/diagrams, separated `toggle` from `delete-request`, standardized `DELETION_BLOCKED_BY_LEGAL_HOLD`, and preserved `audit_events`'s immutability trigger via external CLI reset (`scripts/reset_demo_db.py`).
* **Audit Chain, Independent Anchoring, Directional Keys & Auth (`ADR-011`, `ADR-012`, `ADR-015`, `ADR-016`):** Partitioned `audit_events` per-user `(user_id, user_chain_seq)` capturing `CONSENT_DENIED`, `notice_snapshot_hash`, and non-PII `sharing_metadata`; added independent signed `audit_hash_roots` checkpoints (`/api/audit/roots/{user_id}`); split outbound vs inbound per-fiduciary HMAC keys with `kid` rotation/revocation (`/api/admin/webhooks/keys/*`) & compromise pause runbook; replaced WeasyPrint with **ReportLab**; split Citizen & Admin JWT secrets (`aud`/`exp`/`jti`); and added **Redis 7**, CSRF (`Origin` + `X-Aether-CSRF`), CORS, and CSP controls.
* **Deterministic Illustrative Privacy Exposure Index (`ADR-006`):** Replaced "Privacy Health Score" with bounded `[0, 100]`, non-regulatory **Privacy Exposure Index** (`clamp(4*N_optional_active + 8*N_high_risk_active + 4*N_med_risk_active + 5*N_dlq, 0, 100)`, `LOWER_IS_LESS_EXPOSURE`), yielding `28/100` on seeded baseline (inverse `100 - 28 = 72/100` blueprint mapping) and dropping live to `16/100` upon Reliance withdrawal.

---

## 5. Requirements-to-Architecture Traceability

| Blueprint Requirement | Primary Specification(s) | Core Technical Implementation Targets | Verification ID(s) |
|---|---|---|---|
| **Screen 1 — My Data Footprint & Exposure Index (`28/100`)** | `PRODUCT_REQUIREMENTS.md`, `SCREEN_SPECIFICATIONS.md`, `API_CONTRACTS.md` | `apps/citizen-web/src/app/page.tsx`, `GET /api/dashboard/{user_id}`, deterministic Illustrative Exposure Index Engine | `AC-01`, `NEG-01`, `NEG-10`, `NEG-12` |
| **Screen 2 — Company Detail, Flow Graph & `CONSENT`-Scoped Withdrawal** | `SCREEN_SPECIFICATIONS.md`, `COMPONENT_DESIGN.md`, `DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md` | `/fiduciaries/[fid]`, `@xyflow/react` + accessible list, `POST /api/consents/toggle` (`GRANT`/`DENY`/`WITHDRAW`), `POST /api/consents/delete-request` | `AC-02`, `AC-03`, `AC-11`, `NEG-10`, `NEG-14`, `NEG-21` |
| **Screen 3 — Fail-Closed AI Notice & Screenshot Scanner (EN/HI/MR)** | `AI_DOCUMENT_INTELLIGENCE_SPEC.md`, `SCREEN_SPECIFICATIONS.md` | `/scanner`, `POST /api/notice/analyze`, `ai_scanner` module, `notice_analyses`, non-mutating `DRAFT_REVIEW_ONLY` | `AC-08`, `AC-09`, `AC-10`, `NEG-07`..`NEG-09`, `NEG-18`, `NEG-20`, `NEG-23` |
| **Screen 4 — Rule 4 History, Root Anchor Verification & JSON/PDF Export** | `SCREEN_SPECIFICATIONS.md`, `API_CONTRACTS.md`, `DECISION_LOG.md` | `/history`, `GET /api/audit/history/{user_id}`, `/verify`, `/verify-chain/{user_id}`, `/roots/{user_id}`, `/export/{user_id}` (JSON + ReportLab PDF) | `AC-06`, `AC-07`, `NEG-11`, `NEG-15`, `NEG-17`, `NEG-19`, `NEG-24` |
| **Simulated Fiduciaries (`Reliance`, `BEST`, `Tata`) & Directional `kid` Webhooks** | `COMPONENT_DESIGN.md`, `ERD.md`, `openapi.yaml` | `services/fiduciary-simulator` (`/mock/{company}/webhook/consent`), Outbox Dispatcher, `/api/webhooks/fiduciary-ack`, `webhook_key_states` | `AC-04`, `AC-05`, `AC-12`, `NEG-03`..`NEG-06`, `NEG-17`, `NEG-22` |
| **Five Core Tables, Extensions & Data-Blind Storage** | `ERD.md`, `DATA_DICTIONARY.md`, `PRIVACY_DATA_MAP.md` | PostgreSQL `public.*` (5 core + 6 extensions) + `simulator.*` | `NEG-11`, `NEG-13`, `NEG-18` |
| **Supporting DPO / Auditor Console** | `COMPONENT_DESIGN.md`, `SCREEN_SPECIFICATIONS.md`, `USER_JOURNEYS.md` | Separate `apps/admin-web`, RBAC `/api/admin/*`, `admin_operators`, DLQ retry, `kid` rotate/revoke, fault injection | `AC-12`, `UJ-07`, `NEG-02`, `NEG-22` |
| **Three-Minute Judge Demo** | `THREE_MINUTE_DEMO_STORYBOARD.md` | Full orchestrated flow `0:00–3:00` across Screens 1–4 + Simulators + EN/HI/MR (`28 -> 16`) | `AC-01`..`AC-10` |

---

## 6. Regulatory Questions, Limitations & Security Blockers

### Regulatory Limitations
1. **Unregistered Prototype:** DPBI's Consent Manager portal (`dpbi.gov.in`) launched **13 November 2026** (Rule 4 / First Schedule). AETHER '27 is **not** incorporated in India, lacks the **₹2 crore net worth** CA certificate, lacks independent DPBI assurance certification, and is **not** registered.
2. **Main Fiduciary Provisions Effective 13 May 2027:** Under G.S.R. 843(E), core fiduciary duties, Data Principal rights (Sec 5, 6(1)–(6), 8(7)), and penalties commence **13 May 2027** (ahead of Dec 2026 status).
3. **Seven-Year Retention Clarification:** Rule 4 First Schedule Part B Item 4(c) mandates **7-year retention of Consent Manager consent/notice/sharing records**—NOT raw personal data (prohibited by Part B Item 2 data-blindness). Data Fiduciary processing/security logs carry a **1-year floor** under Rules 8(3) and 6(1)(e).
4. **Language Scope:** Prototype supports **3** languages (`en`, `hi`, `mr`), whereas statutory Sections 5(3)/6(3) require English + all **22 Eighth Schedule** languages in production.

### Security Risks & Remaining Blockers
1. **BLOCKER-1 (External Blueprint PDF Missing):** `Citizen-First DPDP Consent Manager — Team Blueprint (Aether' 27).pdf` is still not inside the workspace (`docs/blueprint/`). Phase 2 was built against the team blueprint requirements reproduced in the Phase 2 brief; copy the source PDF into `docs/blueprint/` and perform a final diff check before Phase 3 UI styling freezes.
2. **RESIDUAL-RISK-1 (Keyed Phone Hash Reversibility):** Even with HMAC-SHA-256 + `PHONE_PEPPER_KEY`, Indian 10-digit mobile numbers hold ~$4 \times 10^9$ combinations (~32 bits). Never store raw phones and isolate `PHONE_PEPPER_KEY` from DB backups.
3. **RESIDUAL-RISK-2 (Gemini Free Tier Retention):** If running `GEMINI_TIER_MODE=hackathon_synthetic_demo`, never submit real personal documents (use paid API / Vertex AI `asia-south1` ZDR before any real-user pilot).
4. **PHASE 3 VERIFICATION GATE:** Zero runtime code exists yet; `GATE-01`..`GATE-26` must all pass automated verification during Phase 3 before claiming operational security.

---

## 7. Implementation Dependency Graph

```mermaid
flowchart TD
    B0["Phase 2.1 Approval + Copy Blueprint PDF to docs/blueprint/"] --> P1["1. Docker Compose (Postgres 16 + Redis 7) & Shared Types"]
    P1 --> P2["2. Alembic Migrations (0001-0003) + Seed (28/100 Exposure Index)"]
    P2 --> P3["3. FastAPI Auth/CSRF + Exposure Engine + Consent Toggle/Outbox"]
    P2 --> P4["4. Fiduciary Simulator (Reliance/BEST/Tata + Directional kid HMAC/Idempotency)"]
    P3 --> M1["MILESTONE 1 (Jan 10): Verifiable Core API + Simulator E2E"]
    P4 --> M1

    M1 --> P5["5. Citizen Web Shell + EN/HI/MR i18n + Screen 1"]
    P5 --> P6["6. Screen 2 Detail + React Flow + Withdraw/Delete Modals"]
    P6 --> M2["MILESTONE 2 (Jan 17): Live UI Withdrawal Exposure 28->16"]

    M2 --> P7["7. Screen 3 Fail-Closed Gemini AI Scanner + RAM Stream + OCR/PII Guard"]
    M2 --> P8["8. Screen 4 Audit Timeline + Ed25519 + audit_hash_roots Verify + PDF/JSON"]
    P7 --> M3["MILESTONE 3 (Jan 24): Complete 4-Screen Citizen MVP"]
    P8 --> M3

    M3 --> P9["9. Supporting Admin Console (apps/admin-web + RBAC + kid Rotate/Revoke)"]
    P9 --> P10["10. Full QA (AC-01..12, NEG-01..24, axe-core) & Security Sign-Off"]
    P10 --> M4["MILESTONE 4 (Jan 29): Demo Freeze & 3-Min Judge Rehearsal"]
```

---

## 8. Week-by-Week Build Plan & First Milestone

* **Pre-Freeze Gate (Before Jan 4 Code Kickoff):** Copy `Citizen-First DPDP Consent Manager — Team Blueprint (Aether' 27).pdf` into `docs/blueprint/` and sign off final PDF-to-spec verification.
* **Week 1 (Jan 4–10): Recommended First Implementation Milestone (`Verifiable Core Slice`)** — Stand up Docker Compose (PostgreSQL 16 + Redis 7), generate `packages/shared-types`, apply Alembic `0001`–`0003` (`processing_basis`, `audit_hash_roots`, `webhook_key_states`), build `services/api` core auth/exposure/toggle/outbox/hash-chain + `services/fiduciary-simulator` (`Reliance`, `BEST`, `Tata`) with separate outbound/inbound `kid` keys, and pass `AC-03`–`AC-05`, `AC-11`–`AC-12`, `NEG-03`–`NEG-06`, `NEG-11`, `NEG-21`–`NEG-22` via Pytest.
* **Week 2 (Jan 11–17):** Build `apps/citizen-web` shell, local Radix primitives, EN/HI/MR locales, Screen 1 (`/`) and Screen 2 (`/fiduciaries/[fid]`) with React Flow + accessible list fallback + `processing_basis` badges + live ACK polling (`28 -> 16`).
* **Week 3 (Jan 18–24):** Build RAM-streaming fail-closed Gemini Scanner (`POST /api/notice/analyze` + Screen 3), separate erasure vs legal-hold flow, Ed25519 receipt + independent `audit_hash_roots` verification (`/verify`, `/roots/{user_id}`), and ReportLab PDF + signed JSON export (Screen 4).
* **Week 4 (Jan 25–29):** Build separate `apps/admin-web` supporting console (including `/webhooks` `kid` rotation/revocation), execute full Playwright + `axe-core` + Arcanum prompt-injection + `GATE-01`..`GATE-26` verification, deploy preview environment, and complete 3 timed 3-minute rehearsals.

---

## 9. Exact Items Requiring Team / Mentor Approval Before Phase 3 Kickoff

1. **Copy Original Blueprint PDF (Pre-Freeze Blocker):** Place `Citizen-First DPDP Consent Manager — Team Blueprint (Aether' 27).pdf` into `docs/blueprint/` and verify exact parity across Screen 1–4 specs before requirements freeze.
2. **Approve Phase 2 & 2.1 Architectural Hardening (`DECISION_LOG.md` `ADR-001`–`ADR-016`):**
   - Preserving the 5 blueprint tables (`users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events`) + 6 justified extensions (`consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`, `audit_hash_roots`, `webhook_key_states`) + `simulator` schema (`ADR-001`, `ADR-015`, `ADR-016`).
   - Enforcing explicit `processing_basis` (`CONSENT`, `LEGITIMATE_USE`, `MANDATORY_SERVICE`, `STATUTORY_RETENTION`) scoping withdrawal to `CONSENT` (`ADR-014`).
   - Renaming the illustrative footprint indicator to bounded non-regulatory **Privacy Exposure Index (`28 -> 16`)** (`ADR-006`).
   - Separate outbound vs inbound `kid` webhook keys, `401 KEY_REVOKED`, and compromise outbox pause (`ADR-015`).
   - Adding **Redis 7**, programmatic **ReportLab** PDF exports, enum `reason_code`, per-user `user_chain_seq` + `audit_hash_roots`, and strict fail-closed AI privacy controls (`AI_PRIVACY_GUARD_UNAVAILABLE`, `AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`).
3. **Approve Supporting Admin Console Scope (`apps/admin-web`):** Confirm `apps/admin-web` remains strictly supporting/stretch scope built in Week 4 after the 4 citizen MVP screens pass Milestone 3 (`Jan 24`).
4. **Confirm Gemini Billing / DPA Tier & Tesseract Availability:** Confirm whether `GEMINI_API_KEY` runs in `hackathon_synthetic_demo` / `AI_DPA_VERIFIED=false` (fail-closed synthetic presets only) or `paid_api`/`vertex_zdr` with `AI_DPA_VERIFIED=true`, and confirm `tesseract-ocr` inclusion in the `services/api` Docker image (`OCR_PII_MASKING_ENABLED=true`).
5. **Preserve Phase 1/2/2.1 Git History:** Maintain existing commits (`b1aae82`, `8ce7439`, `e8674e6`, `a9afc0c`) and finalize the Phase 2.1 commit cleanly before Phase 3 kickoff.
