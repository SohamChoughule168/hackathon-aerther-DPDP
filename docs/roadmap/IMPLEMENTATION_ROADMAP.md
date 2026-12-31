# Implementation Roadmap — AETHER '27 (Jan 4–29, 2027)

**Owner:** `aether-architect`, `devops-engineer`, Technical Product Lead
**Date:** 31 December 2026
**Build Window:** 25 Days (**4 January 2027 – 29 January 2027**)

---

## 1. Strategic Sequencing & Critical Path

To guarantee a working vertical slice early and protect demo reliability, Phase 3 implementation follows a **backend-first contract-driven vertical slice**:

```mermaid
flowchart LR
    W1A["Jan 4-6: Docker + Postgres 16 + Alembic 5 Core & Extension Tables + Seed"] --> W1B["Jan 7-8: FastAPI Core (Auth, Dashboard Score, Toggle + Outbox)"]
    W1B --> W1C["Jan 9-10: Fiduciary Simulator (Reliance/BEST/Tata + HMAC + Idempotency)"]
    W1C --> M1["MILESTONE 1 (Jan 10): CLI/Curl E2E Withdrawal + ACK Verified"]

    M1 --> W2A["Jan 11-13: Citizen Web Shell + i18n (EN/HI/MR) + Screen 1 Exposure Index"]
    W2A --> W2B["Jan 14-17: Screen 2 Detail + React Flow + 1-Tap Withdraw Modal"]
    W2B --> M2["MILESTONE 2 (Jan 17): Live UI -> API -> Simulator -> Exposure 28->16 Demo"]

    M2 --> W3A["Jan 18-20: Screen 3 Gemini AI Scanner + PII Scrubber + Draft Card"]
    M2 --> W3B["Jan 21-24: Screen 4 Hash-Chain Ledger + Ed25519 Receipts + JSON/PDF Export + Delete/Legal Hold"]
    W3A --> M3["MILESTONE 3 (Jan 24): Full 4-Screen Citizen MVP Complete"]
    W3B --> M3

    M3 --> W4A["Jan 25-26: Supporting Admin Console (apps/admin-web) + Fault Injection"]
    W4A --> W4B["Jan 27-28: Playwright E2E + axe-core + Security Audit + Prompt Injection Suite"]
    W4B --> W4C["Jan 29: Cloud/Local Deploy Freeze + 3-Min Judge Rehearsal + Submission"]
```

**Earliest End-to-End Working Demo:**
* **Technical API E2E Milestone (Day 7 / Jan 10):** Citizen login -> `GET /api/dashboard/{user_id}` (`28/100` exposure index) -> `POST /api/consents/toggle` -> signed outbound `kid` webhook -> Reliance simulator `PAUSED` -> distinct inbound `kid` ACK -> `audit_events` hash chain & `audit_hash_roots` verified via Pytest/curl.
* **Judge-Visible UI E2E Milestone (Day 14 / Jan 17):** Complete Screen 1 -> Screen 2 -> Live One-Tap Withdrawal -> Live Exposure Index Drop (`28 -> 16`) in browser!

---

## 2. Week-by-Week Execution Plan

### Pre-Freeze Gate (Before Jan 4 Code Kickoff)
* Copy the team's 12-page source PDF (`Citizen-First DPDP Consent Manager — Team Blueprint (Aether' 27).pdf`) into `docs/blueprint/` and sign off blueprint traceability checklist before final requirements freeze.

### Week 1 — Foundation, Database, Core API & Fiduciary Simulators (Jan 4–10, 2027)
* **Deliverables & Tasks:**
  * **Infra (`devops-engineer`):** `docker-compose.yml` (PostgreSQL 16, Redis 7, `api`, `fiduciary-simulator`, `citizen-web`, `admin-web`), `.env.example`, GitHub Actions CI skeleton.
  * **Shared Contracts (`aether-architect`):** Generate Pydantic v2 + TypeScript types from `docs/api/openapi.yaml` in `packages/shared-types/`.
  * **Database (`backend-engineer`):** SQLAlchemy 2.0 models + Alembic migrations `0001`–`0003` (5 blueprint core tables + 6 extension tables including `audit_hash_roots` & `webhook_key_states` + isolated `simulator` schema + append-only trigger on `audit_events`). Seed script for demo citizens (`Aarav`, `Priya`) + Reliance, BEST, Tata purposes (`processing_basis` set cleanly, exposure index calibrated to `28/100`).
  * **Core API (`backend-engineer`):** Auth cookie session + IDOR guard, deterministic Illustrative Privacy Exposure Index service, `GET /api/dashboard/{user_id}`, `GET /api/fiduciaries/{fid}/consents`, `POST /api/consents/toggle` (`GRANT` / `DENY` / `WITHDRAW` with `processing_basis == 'CONSENT'` guard) + ACID outbox enqueue + SHA-256 hash chain + Async Outbox Dispatcher with directional `kid` keys.
  * **Fiduciary Simulators (`backend-engineer`):** `services/fiduciary-simulator` hosting `/mock/{company}/webhook/consent`, separate outbound/inbound HMAC-SHA-256 `kid` verification/signing (`401 KEY_REVOKED` for revoked keys), ±300s timestamp check, nonce cache, idempotency table, `ACTIVE -> PAUSED -> DELETED` virtual registry, and signed ACK callback.
* **Exit Gate (Jan 10):** Pytest integration suite passes full withdrawal + `processing_basis` `422` guard + replay/revoked-`kid` rejection + 503 retry idempotency test against live Docker PostgreSQL.

### Week 2 — Citizen Frontend Shell, EN/HI/MR i18n, Footprint & Company Detail (Jan 11–17, 2027)
* **Deliverables & Tasks:**
  * **UI Primitives (`frontend-engineer`):** Next.js App Router scaffold in `apps/citizen-web`, local Radix + Tailwind components (zero blocked `shadcn` CLI), `Noto Sans` + `Noto Sans Devanagari` fonts, persistent prototype/simulator disclosure banner.
  * **Localization (`frontend-engineer`):** Complete verified translation bundles `src/locales/{en,hi,mr}.json` + live language switcher synced with `PATCH /api/users/{user_id}/preferences`.
  * **Screen 1 (`/`):** Interactive Illustrative Privacy Exposure Index ring + factor-breakdown popover (non-regulatory notice), summary metrics, Reliance/BEST/Tata cards, company & risk-severity filters.
  * **Screen 2 (`/fiduciaries/[fid]`):** `@xyflow/react` mini data-flow diagram + accessible text list fallback, categorized purpose cards (`Active (Required)`, `Optional`, `Legal Hold`, `Risk Flag`) with `processing_basis` + 5 distinct lifecycle states, 3-bullet plain-language summaries, explicit withdrawal/denial confirmation modal, live ACK polling indicator.
* **Exit Gate (Jan 17):** Live browser walkthrough of Screens 1 & 2 switches languages cleanly (`EN <-> HI <-> MR`) and completes Reliance marketing withdrawal with live exposure index drop (`28 -> 16`).

### Week 3 — AI Privacy Notice Scanner, Erasure vs Legal Hold & Audit Export (Jan 18–24, 2027)
* **Deliverables & Tasks:**
  * **Gemini Scanner Backend (`ai-document-intelligence` + `backend-engineer`):** `POST /api/notice/analyze` with magic-byte checks, EXIF stripping, RAM-only buffer handling, fail-closed pre-Gemini regex + local OCR PII scrubber (`503 AI_PRIVACY_GUARD_UNAVAILABLE`), fail-closed `GEMINI_TIER_MODE`/`AI_DPA_VERIFIED` provider gate (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET` restricting unverified tiers to synthetic presets), untrusted-input isolation prompt, strict `google-genai` JSON schema, confidence & human-review gates, rate limiting (`10 req/min`).
  * **Screen 3 (`/scanner`):** Drag-and-drop file/text input + seeded sample dark-pattern notice button, EN/HI/MR explanation tabs, separated Evidence Quote vs AI Interpretation cards, confidence indicators, fail-closed synthetic-mode notice, non-mutating Reviewable Draft Card.
  * **Deletion & Legal Hold (`backend-engineer`):** Separate `POST /api/consents/delete-request` enforcing `WITHDRAWN` precondition and `LEGAL_HOLD_ACTIVE` block (`422` + `DELETION_BLOCKED_BY_LEGAL_HOLD` audit event).
  * **Screen 4 (`/history`):** Paginated audit timeline (including `CONSENT_DENIED`, `notice_snapshot_hash`, and `sharing_metadata`), Ed25519 receipt signing, independent `audit_hash_roots` anchor checkpointing, `GET /api/audit/receipts/{id}/verify` & `/roots/{user_id}`, `GET /api/audit/export/{user_id}?format=json|pdf` with programmatic **ReportLab** PDF (zero HTML/SSRF risk) & scope disclosure box.
* **Exit Gate (Jan 24):** All 4 Citizen MVP screens functional end-to-end; fail-closed AI checks verified; AI scanner detects pre-ticked/bundled/excessive fields in Hindi/Marathi without mutating DB consents; legal hold blocks deletion cleanly; JSON/PDF receipts + root anchors verify cryptographically.

### Week 4 — Supporting Admin Console, Full QA, Security Audit & Demo Freeze (Jan 25–29, 2027)
* **Deliverables & Tasks:**
  * **Supporting Admin Console (`admin-console-engineer` — Jan 25–26):** Separate `apps/admin-web` with RBAC login (`DPO_VIEWER`, `AUDITOR`, `ADMIN`), simulator health panel, webhook DLQ retry UI, directional `kid` key rotation/revocation UI (`/webhooks`), fault-injection toggles, hash-chain + root anchor verifier, and `ADMIN` demo reset button.
  * **QA & Security Regression (`qa-engineer` + `privacy-security-reviewer` — Jan 27–28):** Playwright E2E suite covering AC-01..AC-12, negative tests NEG-01..NEG-24, `axe-core` WCAG 2.2 AA scan in EN/HI/MR, prompt injection & fail-closed AI test sweep, read-only security sign-off against `GATE-01..26`.
  * **Freeze & Rehearsal (`devops-engineer` + Team — Jan 29):** Production-preview deployment (Vercel + managed API/Postgres or locked local demo container bundle), pre-warmed Gemini sample fallback check, 3 timed rehearsals of `THREE_MINUTE_DEMO_STORYBOARD.md`.
* **Exit Gate (Jan 29):** Zero open critical/high security findings; CI green; 3 consecutive glitch-free 3-minute demo rehearsals under 180 seconds.

---

## 3. Recommended First Implementation Milestone (Phase 3 Kickoff)

**Milestone 0 -> 1 ("Verifiable Core Slice", Jan 4–10):**
Before building any React page or Gemini prompt, implement:
1. Dockerized PostgreSQL 16 + Alembic `0001`–`0003` + deterministic seed script (`processing_basis` + `audit_hash_roots` + `webhook_key_states`).
2. `services/api` auth session + `GET /api/dashboard/{user_id}` (`28/100` exposure index) + `POST /api/consents/toggle` + Outbox + SHA-256 audit hash chain + anchor checkpoints.
3. `services/fiduciary-simulator` (`Reliance`, `BEST`, `Tata`) with separate outbound/inbound `kid` HMAC verification, replay cache, idempotency, and signed ACK callback.

Why this first? Every visual screen, score update, audit receipt, and demo transition depends on rock-solid state integrity and signed webhooks.
