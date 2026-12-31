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

    M1 --> W2A["Jan 11-13: Citizen Web Shell + i18n (EN/HI/MR) + Screen 1 Footprint"]
    W2A --> W2B["Jan 14-17: Screen 2 Detail + React Flow + 1-Tap Withdraw Modal"]
    W2B --> M2["MILESTONE 2 (Jan 17): Live UI -> API -> Simulator -> Score 72->84 Demo"]

    M2 --> W3A["Jan 18-20: Screen 3 Gemini AI Scanner + PII Scrubber + Draft Card"]
    M2 --> W3B["Jan 21-24: Screen 4 Hash-Chain Ledger + Ed25519 Receipts + JSON/PDF Export + Delete/Legal Hold"]
    W3A --> M3["MILESTONE 3 (Jan 24): Full 4-Screen Citizen MVP Complete"]
    W3B --> M3

    M3 --> W4A["Jan 25-26: Supporting Admin Console (apps/admin-web) + Fault Injection"]
    W4A --> W4B["Jan 27-28: Playwright E2E + axe-core + Security Audit + Prompt Injection Suite"]
    W4B --> W4C["Jan 29: Cloud/Local Deploy Freeze + 3-Min Judge Rehearsal + Submission"]
```

**Earliest End-to-End Working Demo:**
* **Technical API E2E Milestone (Day 7 / Jan 10):** Citizen login -> `GET /api/dashboard/{user_id}` (`72/100`) -> `POST /api/consents/toggle` -> signed webhook -> Reliance simulator `PAUSED` -> signed ACK -> `audit_events` hash chain verified via Pytest/curl.
* **Judge-Visible UI E2E Milestone (Day 14 / Jan 17):** Complete Screen 1 -> Screen 2 -> Live One-Tap Withdrawal -> Live Score Update (`72 -> 84`) in browser!

---

## 2. Week-by-Week Execution Plan

### Week 1 — Foundation, Database, Core API & Fiduciary Simulators (Jan 4–10, 2027)
* **Deliverables & Tasks:**
  * **Infra (`devops-engineer`):** `docker-compose.yml` (PostgreSQL 16, Redis 7, `api`, `fiduciary-simulator`, `citizen-web`, `admin-web`), `.env.example`, GitHub Actions CI skeleton.
  * **Shared Contracts (`aether-architect`):** Generate Pydantic v2 + TypeScript types from `docs/api/openapi.yaml` in `packages/shared-types/`.
  * **Database (`backend-engineer`):** SQLAlchemy 2.0 models + Alembic migrations `0001`–`0003` (5 blueprint core tables + 4 extensions + isolated `simulator` schema + append-only trigger on `audit_events`). Seed script for demo citizens (`Aarav`, `Priya`) + Reliance, BEST, Tata purposes calibrated to `72/100`.
  * **Core API (`backend-engineer`):** Auth cookie session + IDOR guard, deterministic Privacy Health Score service, `GET /api/dashboard/{user_id}`, `GET /api/fiduciaries/{fid}/consents`, `POST /api/consents/toggle` with ACID outbox enqueue + SHA-256 hash chain + Async Outbox Dispatcher.
  * **Fiduciary Simulators (`backend-engineer`):** `services/fiduciary-simulator` hosting `/mock/{company}/webhook/consent`, HMAC-SHA-256 verification/signing, ±300s timestamp check, nonce cache, idempotency table, `ACTIVE -> PAUSED -> DELETED` virtual registry, and signed ACK callback.
* **Exit Gate (Jan 10):** Pytest integration suite passes full withdrawal + replay rejection + 503 retry idempotency test against live Docker PostgreSQL.

### Week 2 — Citizen Frontend Shell, EN/HI/MR i18n, Footprint & Company Detail (Jan 11–17, 2027)
* **Deliverables & Tasks:**
  * **UI Primitives (`frontend-engineer`):** Next.js App Router scaffold in `apps/citizen-web`, local Radix + Tailwind components (zero blocked `shadcn` CLI), `Noto Sans` + `Noto Sans Devanagari` fonts, persistent prototype/simulator disclosure banner.
  * **Localization (`frontend-engineer`):** Complete verified translation bundles `src/locales/{en,hi,mr}.json` + live language switcher synced with `PATCH /api/users/{user_id}/preferences`.
  * **Screen 1 (`/`):** Interactive Privacy Health Score ring + point-breakdown popover, summary metrics, Reliance/BEST/Tata cards, company & risk-severity filters.
  * **Screen 2 (`/fiduciaries/[fid]`):** `@xyflow/react` mini data-flow diagram + accessible text list fallback, categorized purpose cards (`Active (Required)`, `Optional`, `Legal Hold`, `Risk Flag`), 3-bullet plain-language summaries, explicit withdrawal confirmation modal, live ACK polling indicator.
* **Exit Gate (Jan 17):** Live browser walkthrough of Screens 1 & 2 switches languages cleanly (`EN <-> HI <-> MR`) and completes Reliance marketing withdrawal with live score progression (`72 -> 84`).

### Week 3 — AI Privacy Notice Scanner, Erasure vs Legal Hold & Audit Export (Jan 18–24, 2027)
* **Deliverables & Tasks:**
  * **Gemini Scanner Backend (`ai-document-intelligence` + `backend-engineer`):** `POST /api/notice/analyze` with magic-byte checks, EXIF stripping, RAM-only buffer handling, pre-Gemini regex PII scrubber, untrusted-input isolation prompt, strict `google-genai` JSON schema, confidence & human-review gates, rate limiting (`10 req/min`).
  * **Screen 3 (`/scanner`):** Drag-and-drop file/text input + seeded sample dark-pattern notice button, EN/HI/MR explanation tabs, separated Evidence Quote vs AI Interpretation cards, confidence indicators, non-mutating Reviewable Draft Card.
  * **Deletion & Legal Hold (`backend-engineer`):** Separate `POST /api/consents/delete-request` enforcing `WITHDRAWN` precondition and `LEGAL_HOLD_ACTIVE` block (`422` + `DELETION_BLOCKED_BY_LEGAL_HOLD` audit event).
  * **Screen 4 (`/history`):** Paginated audit timeline, Ed25519 receipt signing & `GET /api/audit/receipts/{id}/verify`, `GET /api/audit/export/{user_id}?format=json|pdf` with programmatic **ReportLab** PDF (zero HTML/SSRF risk) & scope disclosure box.
* **Exit Gate (Jan 24):** All 4 Citizen MVP screens functional end-to-end; AI scanner detects pre-ticked/bundled/excessive fields in Hindi/Marathi without mutating DB consents; legal hold blocks deletion cleanly; JSON/PDF receipts verify cryptographically.

### Week 4 — Supporting Admin Console, Full QA, Security Audit & Demo Freeze (Jan 25–29, 2027)
* **Deliverables & Tasks:**
  * **Supporting Admin Console (`admin-console-engineer` — Jan 25–26):** Separate `apps/admin-web` with RBAC login (`DPO_VIEWER`, `AUDITOR`, `ADMIN`), simulator health panel, webhook DLQ retry UI, fault-injection toggles, hash-chain verifier, and `ADMIN` demo reset button.
  * **QA & Security Regression (`qa-engineer` + `privacy-security-reviewer` — Jan 27–28):** Playwright E2E suite covering AC-01..AC-12, negative tests NEG-01..NEG-20, `axe-core` WCAG 2.2 AA scan in EN/HI/MR, prompt injection test sweep, read-only security sign-off against `GATE-01..22`.
  * **Freeze & Rehearsal (`devops-engineer` + Team — Jan 29):** Production-preview deployment (Vercel + managed API/Postgres or locked local demo container bundle), pre-warmed Gemini sample fallback check, 3 timed rehearsals of `THREE_MINUTE_DEMO_STORYBOARD.md`.
* **Exit Gate (Jan 29):** Zero open critical/high security findings; CI green; 3 consecutive glitch-free 3-minute demo rehearsals under 180 seconds.

---

## 3. Recommended First Implementation Milestone (Phase 3 Kickoff)

**Milestone 0 -> 1 ("Verifiable Core Slice", Jan 4–10):**
Before building any React page or Gemini prompt, implement:
1. Dockerized PostgreSQL 16 + Alembic `0001`–`0003` + deterministic seed script.
2. `services/api` auth session + `GET /api/dashboard/{user_id}` + `POST /api/consents/toggle` + Outbox + SHA-256 audit hash chain.
3. `services/fiduciary-simulator` (`Reliance`, `BEST`, `Tata`) with HMAC verification, replay cache, idempotency, and signed ACK callback.

Why this first? Every visual screen, score update, audit receipt, and demo transition depends on rock-solid state integrity and signed webhooks.
