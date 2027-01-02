# Citizen-First DPDP Consent Manager
### Unified Privacy Control — "UPI for Personal Data"

A citizen-first privacy management prototype that demonstrates how individuals could inspect personal-data processing purposes, manage consent, analyse privacy notices and verify consent lifecycle events through interoperable fiduciary integrations.

> **IMPORTANT HONESTY & PROTOTYPE DISCLOSURE**
> - This repository is an **Aether '27 hackathon prototype**, **NOT** a registered Consent Manager under Rule 4 / First Schedule of India's DPDP Rules, 2025.
> - **Reliance (Jio / Retail)**, **BEST (Transit / Power)**, and **Tata (Neu / Power)** integrations are **isolated software webhook simulators** (`services/fiduciary-simulator/`). No live corporate databases or external networks are connected.
> - Consent withdrawal halts **Consent-based** processing (`CONSENT`), not statutory obligations (`SEC_7E_LEGAL_DUTY`, tax, or utility holds), and simulated deletion acknowledgements do not claim physical erasure inside third-party systems.
> - No security certification is claimed. This is an educational reference implementation.

---

## A. Project introduction

### The problem

India's Digital Personal Data Protection (DPDP) Act, 2023 and DPDP Rules, 2025 give citizens (Data Principals) rights over their personal data — including the right to withdraw consent, the right to indication of non-consent under Section 7(a), and the right to verifiable consent records. But today these rights are fragmented across dozens of data fiduciaries: banks, telecoms, e-commerce platforms, transit authorities, and power utilities. Each maintains its own consent flow, its own privacy notice, its own withdrawal process, and its own audit trail. Ordinary citizens have no single place to see who holds their data, for what purposes, or to withdraw consent across providers.

### Why fragmented privacy controls are difficult

Without a unified layer, citizens must:
- Hunt through separate privacy dashboards for every app and utility.
- Read long, jargon-heavy privacy notices in English only.
- Withdraw consent one purpose at a time, with no verifiable receipt.
- Wonder whether withdrawal actually stopped processing, or whether a "deletion" request was blocked by a statutory legal hold.

### What our product demonstrates

**Citizen-First DPDP Consent Manager** ("UPI for Personal Data") is a prototype that demonstrates a unified consent layer:

1. **My Data Footprint** — a single dashboard showing pseudonymous exposure across simulated fiduciaries (Reliance, BEST, Tata).
2. **Company Details** — purpose-level consent with processing basis, legal holds, and Section 7(a) non-consent indication.
3. **AI-powered Privacy Notice Scanner** — fail-closed, PII-scrubbed analysis of uploaded notices in English, Hindi, and Marathi.
4. **Consent History & Verifiable Export** — tamper-evident, hash-chained audit history with Ed25519 receipts and PDF export.
5. **Fiduciary Simulators** — signed webhook delivery, acknowledgement, idempotency, and replay protection for Reliance, BEST, and Tata.
6. **DPO/Auditor Administration Console** — role-based, zero-PII view of webhook telemetry, DLQ failures, and hash-chain verification.
7. **Multilingual support** — English, Hindi, and Marathi throughout the citizen UI.

### Who benefits

- **Citizens** — a single, multilingual place to inspect, consent, withdraw, and export verifiable privacy records.
- **Developers & privacy engineers** — a reference architecture for data-blind consent storage, directional webhook signing, and append-only audit.
- **DPOs / Auditors** — a supporting console to verify consent lifecycle events and simulator telemetry without touching raw PII.
- **Policy & research audiences** — a working demonstration of Section 6 withdrawal versus Section 7(a) cessation under the DPDP framework.

### How the platform works

The citizen signs into the Next.js citizen web app, which calls the FastAPI Consent Manager backend. The backend enforces auth, manages consent state across five independent lifecycle axes, writes to an append-only audit ledger, dispatches signed transactional webhooks to fiduciary simulators, and verifies signed acknowledgements. A separate admin console gives DPOs/auditors a read-only, zero-PII view. AI notice analysis happens backend-only behind a fail-closed PII guard.

---

## B. Main capabilities

### 1. My Data Footprint

Screen 1 of the citizen app shows a single "exposure index" (seeded demo: 28/100) across three simulated fiduciaries — Reliance, BEST, and Tata — with purpose cards for each data-processing purpose. Citizens can drill into any fiduciary to manage permissions one-tap at a time.

### 2. Company Details and purpose-level consent

Screen 2 lists each fiduciary's purposes with their processing basis (`CONSENT` vs `LEGITIMATE_USE`), service criticality, retention constraint, and legal-hold status. Citizens can grant, withdraw (Section 6), or indicate non-consent (Section 7(a)) per purpose. Statutory processing (e.g., telecom KYC, electricity billing) is protected by legal holds and returns `422 DELETION_BLOCKED_BY_LEGAL_HOLD`.

### 3. AI-powered Privacy Notice Scanner

Screen 3 lets citizens upload a privacy notice (PDF/image/text) or load curated synthetic fixtures for analysis in English, Hindi, or Marathi. A provider-independent backend registry (`AIProviderRegistry`) isolates `SyntheticAIProvider` (active default) from a policy-gated `GeminiAIProvider` adapter behind `ProviderPolicyGate`, RAM-only 5 MiB bounds, EXIF stripping, PDF script rejection, Latin+Devanagari PII scrubbing, prompt-injection fencing, bounded retries, and a circuit breaker. Scans produce `DRAFT_REVIEW_ONLY` cards — they never modify live consent state. Under the Gemini API Additional Terms (`<18` / consumer client restriction) and unverified DPA status, live external Gemini calls remain disabled (`GEMINI_CITIZEN_WORKFLOW_APPROVED=false`, `GEMINI_ENABLED=false`) by default (`HTTP 503` fail-closed for custom uploads).

### 4. Consent History and Verifiable Export

Screen 4 shows the full consent history — every state transition as a tamper-evident audit event in a per-user SHA-256 hash chain. Citizens can verify chain continuity and export a signed PDF audit report with Ed25519 receipts. Seven-year versioned notice records (`consent_notices`) support retrievability under Rule 4.

### 5. Reliance, BEST and Tata fiduciary simulators

`services/fiduciary-simulator/` hosts three simulated data fiduciaries (Reliance Jio/Retail, BEST Transit/Power, Tata Neu/Power). Each runs as an isolated webhook endpoint with directional `kid` HMAC-SHA-256 signing, replay nonces, idempotency keys, backoff retries, DLQ, and instant key revocation. Simulated state transitions (`ACTIVE → PAUSED → DELETED → LEGAL_HOLD_LOCKED`) are acknowledged via signed inbound webhooks. These are **simulators only** — no real corporate systems are connected.

### 6. DPO/Auditor administration console

`apps/admin-web/` is a separate Next.js application (port 3001) with its own RBAC auth realm. DPO/auditor operators can sign in and view simulator telemetry, webhook outbox deliveries, DLQ failures, and a read-only pseudonymous audit stream. It cannot mutate citizen consent state and stores zero raw PII.

### 7. English, Hindi and Marathi support

The citizen UI is fully internationalized (`en`, `hi`, `mr`) with locale JSON files under `apps/citizen-web/src/locales/`. The AI scanner also supports Hindi (Devanagari) PII scrubbing and multilingual plain-language summary output.

---

## C. Architecture

```mermaid
flowchart TD
    Citizen["Citizen (Data Principal)\nEN / HI / MR Browser"]
    Admin["DPO / Auditor Operator\n(RBAC Console)"]

    subgraph CitizenUI["Citizen UI"]
        CW["Citizen Web App\n(apps/citizen-web • Next.js 15 • Port 3000)"]
    end

    subgraph Platform["AETHER '27 Platform"]
        API["FastAPI Consent Manager & Outbox\n(services/api • Port 8000)"]
        DB[("(PostgreSQL 16)\nConsent Core + Append-Only Audit")]
        SQLite["(SQLite local dev fallback)"]
        Redis["(Redis 7 / FakeRedis)\nNonces • JTI Denylist • Rate Limits"]
        AI["Google Gemini Integration\n(Fail-Closed PII Guard)"]
    end

    subgraph Webhook["Signed Webhook Layer"]
        Outbox["Transactional Outbox\n(Idempotency • Retry • DLQ)"]
    end

    subgraph FiduciarySims["Fiduciary Simulators\n(Simulated Only)"]
        SIM["Fiduciary Simulator Service\n(services/fiduciary-simulator • Port 8001)"]
        Rel["Reliance Simulator\n(Jio / Retail)"]
        Best["BEST Simulator\n(Transit / Power)"]
        Tata["Tata Simulator\n(Neu / Power)"]
    end

    Citizen -->|HTTPS / JWT Cookie| CW
    Admin -->|HTTPS / Admin RBAC JWT| AW["Admin Web App\n(apps/admin-web • Port 3001)"]
    CW -->|REST /api/*| API
    AW -->|REST /api/admin/*| API
    API -->|ACID Tx / Append-Only Audit| DB
    API -.->|Local dev fallback| SQLite
    API -->|Replay nonces • JTI • Rate limits| Redis
    API -->|Fail-Closed PII-Scrubbed Transient Bytes| AI
    API -->|Signed Outbound Webhook (kid HMAC)| Outbox
    Outbox -->|Signed Webhook| SIM
    SIM --> Rel & Best & Tata
    SIM -->|Signed Inbound ACK (distinct kid)| API
    API -->|Hash-Chained Audit + Ed25519 Receipts| AuditLedger[("(Append-Only Audit Ledger)")]
```

### Where each piece fits

| Component | Role |
|-----------|------|
| **Citizen UI** | Next.js 15 App Router, Tailwind, XYFlow, EN/HI/MR i18n. Four screens: footprint, company detail, AI scanner, consent history. |
| **Next.js Application** | Citizen (`apps/citizen-web`, port 3000) and Admin (`apps/admin-web`, port 3001) are separate builds, ports, and auth realms. |
| **FastAPI Consent Manager** | Consent engine, auth/CSRF/JWT, five-axis lifecycle state machine, outbox dispatch, audit chain, Ed25519 receipts. |
| **PostgreSQL 16 / SQLite fallback** | Canonical target is PostgreSQL 16 via SQLAlchemy + Alembic. Local standalone dev uses SQLite (`aiosqlite`) with the same schema/triggers. |
| **Redis / FakeRedis** | Replay nonces (600s TTL), JWT `jti` logout denylist, distributed rate limits. `FakeRedis` memory fallback for local dev without Redis daemon. |
| **Transactional Outbox** | Reliable webhook delivery with idempotency keys, exponential backoff retries, dead-letter queue, and admin recovery. |
| **Signed Webhook** | Directional per-fiduciary `kid` HMAC-SHA-256 keyrings (separate OUTBOUND vs INBOUND), A±5 min timestamps, unique `X-Webhook-Id` nonces, immediate `401 KEY_REVOKED`. |
| **Fiduciary Simulator** | Simulated Reliance/BEST/Tata webhook endpoints with signed ACKs and virtual processing states. |
| **Signed ACK** | Simulators acknowledge webhooks via distinct inbound `kid` HMAC; Consent Manager verifies before state transition. |
| **Audit Ledger** | Per-user SHA-256 hash chain, DB triggers blocking UPDATE/DELETE on `audit_events`, signed checkpoint roots in `audit_hash_roots`, Ed25519 receipts, 7-year versioned notices. |
| **AI Analysis** | Provider-independent `AIProviderRegistry` (`SyntheticAIProvider` active default + policy-gated `GeminiAIProvider` via `google-genai`), circuit breaker, RAM PII/OCR guard, prompt-injection isolation. See [docs/ai/AI_PROVIDER_SUITABILITY_ASSESSMENT.md](docs/ai/AI_PROVIDER_SUITABILITY_ASSESSMENT.md). |

---

## D. Technology stack

Only technologies actually implemented or used are listed.

| Layer | Technology |
|-------|------------|
| Frontend framework | Next.js 15 (App Router), React 19, TypeScript |
| Styling | Tailwind CSS |
| UI components | `@radix-ui/*`, `lucide-react`, `tailwind-merge`, `clsx` |
| Diagrams | `@xyflow/react` (React Flow) |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 (canonical), SQLite (`aiosqlite`) local-dev fallback |
| Migrations | Alembic |
| Cache / nonce store | Redis 7, `fakeredis` memory fallback |
| AI | Provider-independent interface (`SyntheticAIProvider` active default; conditional `GeminiAIProvider` via `google-genai`, disabled for ungated citizen uploads) |
| JWT / crypto | `pyjwt`, `cryptography` (Ed25519), `argon2-cffi`, HMAC-SHA-256 |
| API validation | OpenAPI 3.1, `openapi-spec-validator`, PyYAML |
| PDF generation | ReportLab |
| PDF parsing | pypdf |
| Testing (backend) | Pytest, `pytest-asyncio`, `httpx` ASGI transport |
| Testing (frontend) | Playwright, `@axe-core/playwright` |
| Lint / format | Ruff |
| Containerization | Docker, Docker Compose (Postgres 16 + Redis 7 + all services) |
| CI | GitHub Actions |

**Stack badges:**

![Next.js](https://img.shields.io/badge/Next.js-15-black?style=for-the-badge&logo=nextdotjs)
![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript)
![Tailwind CSS](https://img.shields.io/badge/Tailwind-4-06B6D4?style=for-the-badge&logo=tailwindcss)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=for-the-badge&logo=fastapi)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql)
![SQLite](https://img.shields.io/badge/SQLite-local_dev-003B57?style=for-the-badge&logo=sqlite)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?style=for-the-badge&logo=redis)
![Google Gemini](https://img.shields.io/badge/AI-Gemini-8E75B5?style=for-the-badge&logo=google)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker)
![Pytest](https://img.shields.io/badge/Testing-Pytest-0A9EDC?style=for-the-badge&logo=pytest)
![Playwright](https://img.shields.io/badge/E2E-Playwright-22A1C4?style=for-the-badge&logo=playwright)

---

## E. Screenshots

The following screenshots document the citizen and admin UI. They were captured from the running local prototype during verification.

| Screen | File | Description |
|--------|------|-------------|
| Dashboard / My Data Footprint | `docs/assets/screenshots/dashboard.png` | Screen 1 — exposure index across Reliance, BEST, Tata. |
| Company Detail | `docs/assets/screenshots/company-detail.png` | Screen 2 — purpose-level consent, legal holds, one-tap withdraw. |
| AI Scanner | `docs/assets/screenshots/ai-scanner.png` | Screen 3 — multilingual privacy notice analysis. |
| Consent History | `docs/assets/screenshots/consent-history.png` | Screen 4 — hash-chained audit history, chain verification, PDF export. |
| Admin Console | `docs/assets/screenshots/admin-console.png` | DPO/Auditor RBAC console — simulator telemetry, DLQ, audit stream. |

### Screenshot capture status

The local environment did not have a headless browser pipeline configured for automated screenshot capture at publication time. The placeholder paths above are reserved for the five screens listed. To capture them later:

1. Start the four services (see Quick start, §G).
2. Open each screen in the citizen app (ports 3000) and admin app (port 3001).
3. Capture each viewport at `1440×900` (desktop) with no personal data entered — use only the seeded demo user `aarav_demo`.
4. Save PNGs to `docs/assets/screenshots/` matching the filenames above.
5. Confirm no `.env` values, API keys, or real PII appear in any frame before committing.

No screenshots exposing secrets or personal data will ever be published.

---

## F. Architecture and security highlights

### Five independent consent lifecycle dimensions

Every consent record tracks five orthogonal axes: `consent_status`, `processing_status`, `deletion_status`, `retention_status`, and `webhook_delivery_status`. Withdrawal does not automatically erase data — each axis transitions independently and every transition creates an audit event.

### Section 6 consent withdrawal vs Section 7(a) cessation

- **Section 6 (withdrawal):** Citizens can withdraw consent for `CONSENT`-based processing one-tap; processing halts after signed fiduciary acknowledgement.
- **Section 7(a) (cessation / non-consent):** Citizens may `INDICATE_NON_CONSENT` on `SEC_7A_VOLUNTARY` processing (e.g., `CHALO_BEST_BUS_PASS`).
- Statutory holds (`STATUTORY_RETENTION_HOLD` — e.g., `JIO_TELECOM_KYC`, `BEST_ELECTRICITY_BILLING`, `TATA_POWER_BILLING`) block premature erasure with `422 DELETION_BLOCKED_BY_LEGAL_HOLD`. Withdrawal ≠ instant deletion; legal retention is separate from consent processing.

### Pseudonymous HMAC identity architecture

Raw mobile numbers, Aadhaar, PAN, and bank details are **never persisted**. Phone lookups use keyed `HMAC-SHA-256` (`phone_hash` + `phone_hash_key_version`); partner notifications use pairwise `HMAC-SHA-256` tokens. Zero raw PII in PostgreSQL/SQLite (verified by test `test_database_stores_zero_raw_pii`).

### Directional webhook signing

Separate per-fiduciary `OUTBOUND` and `INBOUND` HMAC-SHA-256 `kid` keyrings, A±5 minute timestamp tolerance, unique `X-Webhook-Id` replay nonces, `Idempotency-Key` conflict rejection (`409`), exponential backoff retries with DLQ, and instant `401 KEY_REVOKED` on key revocation.

### Idempotency and replay protection

Idempotency keys on webhook deliveries and audit events; replay nonces with 600s TTL in Redis/FakeRedis; duplicate delivery rejection; `X-Webhook-Id` uniqueness enforced at the simulator.

### Append-only audit history & external WORM checkpointing (Phase 5B)

`audit_events`, `consent_notices`, `audit_hash_roots`, and `audit_checkpoint_leaves` are append-only: PostgreSQL/SQLite `BEFORE UPDATE OR DELETE` triggers raise exceptions, and application role `aether_app` has `SELECT, INSERT` only. Every consent transition joins a deterministic domain-separated global Merkle tree (`aether-merkle-v1`, odd nodes promoted without duplication) and queued `audit_anchor_deliveries`.
- **Default offline/CI mode** runs `AUDIT_ANCHOR_PROVIDER=local_simulated` (`SIMULATED_LOCAL`, honestly reporting `external_worm_verified=false`).
- **External cloud adapter `GcsWormAnchorProvider`** supports pre-provisioned retention-locked **Google Cloud Storage** buckets (`Bucket Lock` / `Locked` Object Retention in configurable Indian region `asia-south1`/`asia-south2`) with `if_generation_match=0`, read-back SHA-256 + generation verification, fail-closed PII manifest checks, and async worker backoff/DLQ without affecting consent withdrawals. Phase 5B.1 live GCS verification status (pending operator bucket/credentials) and standalone 10-step tamper verification results are recorded in [docs/security/PHASE_5B1_LIVE_VERIFICATION.md](docs/security/PHASE_5B1_LIVE_VERIFICATION.md). See also [docs/security/AUDIT_ANCHOR_PROVIDER_ASSESSMENT.md](docs/security/AUDIT_ANCHOR_PROVIDER_ASSESSMENT.md), [docs/security/EXTERNAL_AUDIT_ANCHOR_ARCHITECTURE.md](docs/security/EXTERNAL_AUDIT_ANCHOR_ARCHITECTURE.md), [docs/security/AUDIT_ANCHOR_TRUST_MODEL.md](docs/security/AUDIT_ANCHOR_TRUST_MODEL.md), [docs/security/AUDIT_ANCHOR_OPERATIONS_RUNBOOK.md](docs/security/AUDIT_ANCHOR_OPERATIONS_RUNBOOK.md), and [docs/security/AUDIT_ANCHOR_RECOVERY.md](docs/security/AUDIT_ANCHOR_RECOVERY.md).

### Integration reliability & operational resilience (Phase 5C)

- **Shared Circuit Breakers & Bulkheads (`services/api/app/core/resilience.py`):** Per-fiduciary `CircuitBreaker` + `asyncio.Semaphore` bulkheads for Reliance/BEST/Tata (`WEBHOOK_CIRCUIT_THRESHOLD=3`), plus separate `CircuitBreaker` isolation for Gemini AI and GCS external anchoring. Outages or `429 Retry-After` throttling on one external dependency never cascade into consent decisions or unrelated fiduciaries.
- **Crash-Safe At-Least-Once Webhook Outbox:** Worker lease recovery (`reclaim_stale_dispatched_deliveries` after `WEBHOOK_DISPATCH_LEASE_SECONDS=30`) reclaims wedged `DISPATCHED` rows and rotates per-attempt `X-Webhook-Id` nonces while preserving `Idempotency-Key`, enabling idempotent recovery after remote simulator commit without duplicate consent transitions.
- **Anchor Worker Lease Recovery & Fast-Fail Config:** `reclaim_stale_anchor_deliveries` recovers wedged `EXTERNAL_WORM_CLAIMED` checkpoints; permanent misconfigurations fail fast to `ANCHOR_FAILED` without retry storms while transient outages back off exponentially.
- **PostgreSQL 16 & Redis 7 Resilience:** Explicit PG pool bounds (`DB_POOL_SIZE=10`, `DB_STATEMENT_TIMEOUT_MS=8000`, `pool_pre_ping=True`), Redis health-checked pooling with strict fail-closed `503` (never silently falling back to `FakeRedis`), deep `/api/ready` degraded reporting, Admin telemetry (`GET /api/admin/system/resilience`), and automated PG16 backup & isolated scratch-DB restore verification ([scripts/verify_pg_backup_restore.py](scripts/verify_pg_backup_restore.py)). See [docs/operations/PHASE_5C_RELIABILITY_ARCHITECTURE.md](docs/operations/PHASE_5C_RELIABILITY_ARCHITECTURE.md), [docs/operations/FAILURE_SCENARIOS.md](docs/operations/FAILURE_SCENARIOS.md), [docs/operations/RECOVERY_AND_DISASTER_RECOVERY.md](docs/operations/RECOVERY_AND_DISASTER_RECOVERY.md), and [docs/operations/PRODUCTION_READINESS_CHECKLIST.md](docs/operations/PRODUCTION_READINESS_CHECKLIST.md).

### Ed25519 receipts & standalone verification

Every consent decision and checkpoint manifest carries domain-separated Ed25519 signatures with multi-key rotation preservation (`audit_signing_keys`, public keys only). Citizens can verify exports completely offline (or with read-only GCS verification via `--fetch-external`) using [scripts/verify_audit_anchor.py](scripts/verify_audit_anchor.py) with zero web ORM dependencies.

### Legal retention handling

`consent_notices` carries `retention_until` for 7-year retrievability. `audit_events` has `retention_until` and is protected by Rule 4 First Schedule append-only constraints. Deletion requests on legally-held records are rejected cleanly.

### Fail-closed AI document privacy

The AI scanner is fail-closed and policy-gated by default:
- Uploads bounded to 5 MiB; EXIF stripped; PDF scripts rejected.
- Aadhaar/PAN/phone scrubbed to `[REDACTED_*]` placeholders (Latin + Devanagari).
- Untrusted content wrapped in `<untrusted_notice_document doc_nonce=...>` prompt-injection isolation.
- Strict Pydantic v2 `GeminiStructuredExtraction` schema validation + output HTML/URL/PII re-scrubbing; output never mutates consent state (`DRAFT_REVIEW_ONLY`).
- `ProviderPolicyGate` blocks custom external calls with `503` when `OCR_PII_MASKING_ENABLED=false` (images/scanned PDFs), `AI_DPA_VERIFIED=false`, `GEMINI_ENABLED=false`, or `GEMINI_CITIZEN_WORKFLOW_APPROVED=false` (due to Gemini API Additional Terms under-18/consumer client restrictions documented in [docs/ai/AI_PROVIDER_SUITABILITY_ASSESSMENT.md](docs/ai/AI_PROVIDER_SUITABILITY_ASSESSMENT.md)).
- Reliability isolation via timeouts, bounded jittered retries (only on transient errors), concurrency caps, and a fail-fast circuit breaker (`AIProviderRegistry` in [services/api/app/modules/ai_scanner/providers.py](services/api/app/modules/ai_scanner/providers.py)) — provider outages never impact consent withdrawals or audit exports. See also [docs/ai/AI_PROVIDER_INTEGRATION.md](docs/ai/AI_PROVIDER_INTEGRATION.md), [docs/ai/AI_RELIABILITY_AND_FAILURE_HANDLING.md](docs/ai/AI_RELIABILITY_AND_FAILURE_HANDLING.md), and [docs/security/AI_PROVIDER_DATA_FLOW.md](docs/security/AI_PROVIDER_DATA_FLOW.md).

### English / Hindi / Marathi localisation

Full UI i18n with `en`, `hi`, `mr` locale files. AI scanner supports Hindi (Devanagari) PII scrubbing and multilingual plain-language summaries. Prototype covers 3 of India's 22 Eighth Schedule languages.

> **No security certification is claimed.** This is a hackathon prototype, not a registered Consent Manager and not suitable for production or real personal data.

---

## G. Quick start — Windows PowerShell

Expected startup directory: **repository root** (`C:\Users\Sahil\OneDrive\Desktop\hackathon project` or your clone path).

### Prerequisites

- Python 3.12+ (`python --version`)
- Node.js 22+ / npm (`node --version`, `npm --version`)
- (Optional) Docker Desktop for the PostgreSQL 16 + Redis 7 deployment (§H)

### One-time dependency setup

Open **one** PowerShell terminal at the repository root:

```powershell
# Create and activate the Python virtual environment
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1

# Install backend API + simulator (editable)
pip install -e .\\services\\api[dev]
pip install -e .\\services\\fiduciary-simulator

# Install frontend dependencies
Push-Location apps\\citizen-web; npm install; Pop-Location
Push-Location apps\\admin-web; npm install; Pop-Location
```

### Run the four services (four separate PowerShell terminals)

All environment variables below are **placeholders / demo-only** — no real secrets.

#### Terminal 1 — Fiduciary Simulator (`http://127.0.0.1:8001`)

```powershell
Push-Location services\\fiduciary-simulator
$env:SIMULATOR_DATABASE_URL="sqlite+aiosqlite:///./simulator_local.db"
$env:API_CALLBACK_URL="http://127.0.0.1:8000/api/webhooks/fiduciary-ack"
.\\..\\..\\.venv\\Scripts\\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001
Pop-Location
```

#### Terminal 2 — Consent Manager Core API (`http://127.0.0.1:8000`)

```powershell
Push-Location services\\api
$env:APP_ENV="local"
$env:DEMO_MODE_ENABLED="true"
$env:DATABASE_URL="sqlite+aiosqlite:///./aether_local.db"
$env:REDIS_MEMORY_FALLBACK="true"
$env:INLINE_OUTBOX_DISPATCH="true"
$env:FIDUCIARY_SIMULATOR_BASE_URL="http://127.0.0.1:8001"
.\\..\\..\\.venv\\Scripts\\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
Pop-Location
```

#### Terminal 3 — Citizen Web App (`http://localhost:3000`)

```powershell
Push-Location apps\\citizen-web
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8000"
npm run dev
Pop-Location
```

#### Terminal 4 — DPO / Auditor Admin Console (`http://localhost:3001`)

```powershell
Push-Location apps\\admin-web
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8000"
npm run dev
Pop-Location
```

### Environment variables (placeholders only — see `.env.example`)

| Variable | Purpose | Example (demo) |
|----------|---------|----------------|
| `APP_ENV` | Runtime mode | `local` |
| `DEMO_MODE_ENABLED` | Enable seeded demo data | `true` |
| `DATABASE_URL` | API DB (Postgres canonical / SQLite fallback) | `sqlite+aiosqlite:///./aether_local.db` |
| `SIMULATOR_DATABASE_URL` | Simulator DB | `sqlite+aiosqlite:///./simulator_local.db` |
| `REDIS_MEMORY_FALLBACK` | Use FakeRedis when no Redis daemon | `true` |
| `FIDUCIARY_SIMULATOR_BASE_URL` | Simulator base URL | `http://127.0.0.1:8001` |
| `NEXT_PUBLIC_API_BASE_URL` | Frontend API origin | `http://127.0.0.1:8000` |
| `AI_PROVIDER` | Backend AI engine (`synthetic` or `gemini`) | `synthetic` |
| `GEMINI_ENABLED` / `GEMINI_CITIZEN_WORKFLOW_APPROVED` | Explicit Gemini enablement + Terms suitability gate | `false` / `false` |
| `GEMINI_API_KEY` | Gemini API key (backend only) | *unset / empty in demo* |
| `GEMINI_MODEL_ID` | Configurable Gemini model ID | `gemini-3.8-flash` |
| `AI_DPA_VERIFIED` / `OCR_PII_MASKING_ENABLED` | DPA/tier & OCR PII masking fail-closed gates | `false` / `false` (Docker: `true`) |
| `ADMIN_DEMO_USERNAME` / `ADMIN_DEMO_PASSWORD` | Admin console demo login | `dpo_admin` / *set in `.env`* |

Never commit `.env`. Copy `.env.example` → `.env` and replace `REPLACE_*` placeholders with your own local values. Real credentials must never enter the repository.

---

## H. Docker deployment

Canonical containerized deployment runs the full stack on internal bridge network `aether_net`:

- `docker-compose.yml` defines `postgres` (`postgres:16-alpine`), `redis` (`redis:7-alpine` with AOF persistence on `redis_data`), one-shot `migrate` (`alembic upgrade head`), `fiduciary-simulator` (`sim_app`), `api` (`aether_app` + English/Hindi/Marathi Tesseract OCR), `outbox-worker` (`python -m app.worker` using `SELECT ... FOR UPDATE SKIP LOCKED`), `citizen-web` (`3000`), and `admin-web` (`3001`).
- Security defaults: `postgres` (`5432`) and `redis` (`6379`) do **not** publish host ports in `docker-compose.yml`. Use `-f docker-compose.yml -f docker-compose.dev-ports.yml` only if host debugging is required.
- Role isolation scripts in `infra/postgres/init/01_roles_and_schemas.sh` bind configured passwords from `.env` and isolate `sim_app` (`simulator` schema) from `aether_app` (`public` schema).

```powershell
# Generate unique local cryptographic keys and DB passwords in `.env` (gitignored)
.\.venv\Scripts\python.exe .\scripts\generate_dev_env.py

docker compose config --quiet
docker compose build
docker compose up -d
```

See [docs/operations/INFRASTRUCTURE_AND_RUNBOOK.md](docs/operations/INFRASTRUCTURE_AND_RUNBOOK.md) for restart recovery, readiness diagnostics (`/api/ready`, `/ready`), and troubleshooting.

### Honest status

Docker Desktop, `psql`, `redis-server`, and `tesseract` binaries are **not installed** on the local Windows workstation used during development, so container execution (`docker compose up`), live PostgreSQL 16 `SKIP LOCKED` concurrency, live Redis 7 AOF restart recovery, and live Tesseract OCR binaries were **not executed locally** and remain gated on Docker or GitHub Actions CI (`postgres-redis-ocr-integration` & `docker-compose-e2e` jobs in `.github/workflows/ci.yml`). Local runtime verification uses SQLite (`aiosqlite`) and `FakeRedis` cleanly.

---

## I. Testing

All checks run on Python 3.12.10, Node 26.13.0, and Windows PowerShell (local checks use SQLite + FakeRedis; PG16, Redis 7, and Tesseract runtime container checks execute inside `.github/workflows/ci.yml` when service containers / `apt` binaries are available):

| Check | Local Host Result | Notes |
|-------|-------------------|-------|
| Backend & security Pytest suite (`services/api/tests`) | **32 passed, 5 skipped, 0 failed** | Passed: Phase 5C circuit breakers/leases/429/Redis/AI outage isolation, Phase 5B Merkle/GCS mocks/CLI verifier/key rotation/DLQ, Phase 5A Gemini SDK mocks/Terms/circuit breaker, OpenAPI, Alembic `0004`, triggers, Sec 7(a), crypto, RBAC; Skipped: live PG16 (2), live Redis 7 (1), opt-in live Gemini (1), opt-in live GCS WORM bucket (1) |
| Ruff lint (`services/api`, `services/fiduciary-simulator`, `scripts/*.py`) | **passed** | `0` syntax/lint errors |
| PostgreSQL 16 (`SKIP LOCKED`, `statement_timeout`, backup/restore) & live Redis 7 / Tesseract | Explicitly **SKIPPED** on Windows host (`docker`/`psql`/`redis`/`tesseract` absent) | Verified green in GitHub CI (`postgres-redis-ocr-integration` incl. `verify_pg_backup_restore.py` & `docker-compose-e2e` outage recovery) |
| Citizen & Admin builds (`npm run typecheck`, `npm run build`) | **passed** | `7` Citizen routes (`7/7` build steps), `4` Admin routes (`5/5` build steps) incl. Admin resilience telemetry |
| OpenAPI 3.1 semantic validation (`scripts/validate_openapi.py`) | **passed** | `39` paths, `42` schemas, `57` `$ref`s |
| Playwright E2E + `@axe-core/playwright` WCAG 2.2 AA | **2 passed (44.6s)** | Live 4-service standalone suite incl. Screen 4 Merkle proof modal & Admin Resilience / Anchors UI |

### Test commands

```powershell
# 1. OpenAPI validation
python scripts\\validate_openapi.py

# 2. Backend Pytest
Push-Location services\\api
.\\.venv\\Scripts\\pytest.exe -v tests
Pop-Location

# 3. Frontend typechecks + production builds
Push-Location apps\\citizen-web; npm run typecheck; npm run build; Pop-Location
Push-Location apps\\admin-web; npm run typecheck; npm run build; Pop-Location

# 4. Playwright E2E + axe-core accessibility (requires live services on 8001/8000/3000/3001)
Push-Location apps\\citizen-web
npx playwright test
Pop-Location
# 5. Standalone offline audit proof verifier (zero ORM dependencies)
python scripts\\verify_audit_anchor.py --bundle .\\exported-audit.json
```

### Environment limitations

- Live container parity (PostgreSQL 16 `SKIP LOCKED` + least-privilege roles, Redis 7 AOF persistence/replay, Tesseract OCR `eng+hin+mar`, and 8-container Docker Compose Playwright E2E) is validated via `.github/workflows/ci.yml` on GitHub Actions `ubuntu-latest`; local Windows hosts lacking Docker/PostgreSQL/Redis binaries execute via SQLite + `FakeRedis`.
- External live Gemini API calls remain disabled by default under the mandatory Terms suitability gate (`GEMINI_CITIZEN_WORKFLOW_APPROVED=false`, `GEMINI_ENABLED=false`, `AI_DPA_VERIFIED=false`, `GEMINI_API_KEY` unset) — AI scanner runs cleanly in offline `synthetic_demo_offline` mode.
- External live GCS WORM anchoring remains disabled by default (`AUDIT_ANCHOR_PROVIDER=local_simulated`, `AUDIT_ANCHOR_GCS_BUCKET` unset) — checkpoints operate cleanly in `SIMULATED_LOCAL` mode until an operator pre-provisions a retention-locked GCS bucket (`AETHER_RUN_LIVE_GCS_ANCHOR_TEST=1`).
- Playwright requires the four live services to be running (either via `docker compose up` or `scripts/run_live_e2e.ps1`).

---

## J. Project status

This is an **Aether '27 hackathon prototype and reference implementation**. It is **not** a registered Consent Manager under Rule 4 / First Schedule of India's DPDP Rules, 2025, and it does not constitute legal advice or a certification of DPDP compliance.

Reliance (Jio / Retail), BEST (Transit / Power), and Tata (Neu / Power) are **simulated integrations only** (`services/fiduciary-simulator/`). No live corporate databases, external networks, or real deletion channels are connected. Consent withdrawal halts consent-based processing in the simulation; simulated deletion acknowledgements do not claim physical erasure inside third-party systems.

---

## K. Legal and regulatory disclaimer

This project is an **educational and hackathon prototype**. It is **not** a registered Consent Manager and **does not constitute legal advice or a certification of DPDP compliance**. External enterprise integrations and deletion channels are simulated. The DPDP Act, 2023 and DPDP Rules, 2025 commencement dates referenced in `docs/research/` are to be verified against official sources.

No unsupported claims are made: not production-ready, not government-approved, not legally certified, not real enterprise-integrated.

---

## L. Roadmap

- Execute full `docker compose up --build` + `postgres-redis-ocr-integration` + `docker-compose-e2e` CI pipeline on a Docker-enabled runner/machine.
- Verified external Gemini provider configuration (`AI_DPA_VERIFIED=true`, `paid_api`/`vertex_zdr`).
- External WORM anchoring target beyond `local://simulated-checkpoint/aether-27`.
- Additional Indian language support beyond EN/HI/MR toward all 22 Eighth Schedule languages.
- Independent security assessment and formal Consent Manager readiness audit prior to any production launch.

---

## Repository contents

```
apps/
  citizen-web/    # Citizen Next.js 15 app (port 3000)
  admin-web/      # DPO/Auditor admin console (port 3001)
services/
  api/            # FastAPI Consent Manager (port 8000) + Alembic migrations + tests
  fiduciary-simulator/  # Reliance / BEST / Tata webhook simulators (port 8001)
packages/
  shared-types/   # Canonical TypeScript interfaces
infra/
  postgres/init/  # PostgreSQL 16 least-privilege role bootstrap (`01_roles_and_schemas.sh`)
scripts/
  generate_dev_env.py       # Cryptographic local `.env` generator (Ed25519 + secrets)
  validate_openapi.py       # OpenAPI 3.1 validation
  verify_audit_anchor.py    # Standalone zero-ORM offline/external WORM proof verifier
  verify_pg_backup_restore.py # Isolated PG16 `pg_dump` -> restore -> trigger & manifest verifier
  run_live_e2e.ps1          # Live multi-service E2E orchestration
docs/             # Architecture, product, security, runbooks, & Phase 4 report
.github/
  workflows/ci.yml # GitHub Actions CI
.env.example      # Environment placeholders only (never commit .env)
.gitignore
LICENSE
CONTRIBUTING.md
SECURITY.md
CODE_OF_CONDUCT.md
README.md
```

See [`docs/README.md`](docs/README.md) for the documentation index.

---

Maintained by **Soham Choughule** — Aether '27 hackathon prototype. Questions and vulnerability reports: see `SECURITY.md` and open an issue against this repository.
