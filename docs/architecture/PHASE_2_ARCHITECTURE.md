# Phase 2 System & Deployment Architecture — AETHER '27

**Owner:** `aether-architect` & `devops-engineer`
**Date:** 31 December 2026
**Status:** Phase 2 Implementation-Ready Architecture

---

## 1. High-Level Service Architecture

AETHER '27 uses a clean **4-runtime / 1-shared-contract** monorepo architecture matching the prepared workspace directories:

```mermaid
flowchart TB
    subgraph Clients["Frontend Layer (Separate Next.js Apps)"]
        CW["apps/citizen-web\nPort 3000\n4 Citizen MVP Screens"]
        AW["apps/admin-web\nPort 3001\nSupporting Auditor Console"]
        ST["packages/shared-types\nTS & JSON Schema Contracts"]
        CW -.->|"Compile-time types"| ST
        AW -.->|"Compile-time types"| ST
    end

    subgraph Backend["Core Consent Engine (services/api - Port 8000)"]
        API["FastAPI App\nAuth / Dashboard / Consents / Scanner / Audit / Admin"]
        Outbox["Async Outbox Dispatcher\nRetries + Backoff + DLQ"]
        API --> Outbox
    end

    subgraph Data["Persistence Layer (PostgreSQL 16 - Port 5432)"]
        CoreDB[("Schema: public\n5 Core Tables + 4 Extension Tables")]
        SimDB[("Schema: simulator\nIsolated Virtual Partner Registries")]
    end

    subgraph Simulators["Enterprise Simulator Microservice (services/fiduciary-simulator - Port 8001)"]
        SimAPI["Multi-Tenant FastAPI Simulator\n/mock/reliance | /mock/best | /mock/tata"]
    end

    subgraph ExternalAI["External AI Provider"]
        Gemini["Google Gemini API\n(Backend-only google-genai SDK)"]
    end

    CW -->|"HTTPS REST"| API
    AW -->|"HTTPS REST + RBAC"| API
    API --> CoreDB
    Outbox --> CoreDB
    Outbox -->|"Signed HMAC Webhook"| SimAPI
    SimAPI --> SimDB
    SimAPI -->|"Signed ACK Callback"| API
    API -->|"Transient PII-Scrubbed Payload"| Gemini
```

---

## 2. Technology Stack & Architecture Justifications

| Layer | Chosen Tech | Responsibility | Why Preferable to Alternatives | Complexity Introduced & Mitigation |
|---|---|---|---|---|
| **Citizen Web** | **Next.js (App Router), React 19, TypeScript (strict), Tailwind CSS** | SSR/RSC shell, 4 citizen screens, EN/HI/MR i18n, mobile-first layout | Strong TypeScript safety, Vercel-ready deployment, native Server/Client separation preventing secret leakage vs raw SPA | Hydration mismatches on locale/theme -> mitigated via cookie-backed locale + `vercel-react-best-practices` |
| **UI Primitives** | **Local Radix UI + Tailwind components** (`src/components/ui/`) | Accessible Dialog, Tabs, Switch, Badge, Tooltip (WCAG 2.2 AA) | Replaces blocked `shadcn` CLI skill (security audit finding) while retaining full keyboard/ARIA accessibility | Slight manual boilerplate -> copy-once standardized component set in Phase 3 |
| **Flow Visualization** | **@xyflow/react (React Flow)** | Interactive mini data-flow graph on Screen 2 (Company Detail View) | Blueprint explicitly mandates React Flow; provides declarative node/edge rendering for processing vs legal hold | Canvas accessibility risk -> paired with mandatory keyboard-navigable structured ARIA list fallback |
| **Backend API** | **Python 3.12 + FastAPI + Pydantic v2** | REST endpoints, consent state machine, HMAC crypto, Gemini orchestration, OpenAPI | High velocity, async I/O for webhooks/Gemini, native Pydantic v2 strict validation matching `typed-interfaces` | Async SQLAlchemy session lifecycle discipline -> centralized `Depends(get_db)` session scoping |
| **ORM & Migrations** | **SQLAlchemy 2.0 (async) + Alembic** | Typed ORM models, transactional outbox locking, deterministic schema evolution | Prevents raw SQL injection, enforces explicit constraints/enums, clean migration auditability | Async driver quirks (`asyncpg`) -> enforce explicit eager loading, no implicit lazy loads |
| **Database** | **PostgreSQL 16** | ACID transactions, append-only hash-chained `audit_events`, outbox queue, isolated `simulator` schema | Supports `UUID`, `JSONB`, `TIMESTAMPTZ`, `SELECT ... FOR UPDATE SKIP LOCKED`, partial unique indexes | Requires Docker in local dev -> single `docker compose up postgres` command |
| **AI Provider** | **Google Gemini (`google-genai` SDK, `gemini-2.5-flash`)** | Multimodal screenshot/PDF/text analysis with structured JSON output | Native vision + Devanagari (Hindi/Marathi) + schema-enforced JSON without external OCR pipeline | External API latency/rate limits & injection risk -> transient buffer, PII scrubbing, confidence gate |
| **Simulators** | **Separate FastAPI Service (`services/fiduciary-simulator`)** | Simulate Reliance, BEST, Tata webhook endpoints, replay/idempotency, `ACTIVE->PAUSED->DELETED` | Proves real network boundary, HMAC signatures, 503 failure injection, and async callbacks vs in-memory stubs | Two backend services to run locally -> unified via `docker-compose.yml` |
| **Audit Signing** | **cryptography (Ed25519) + SHA-256 + ReportLab** | Per-user hash-chained `audit_events`, multi-key Ed25519 receipts, programmatic PDF export | Public-key receipt verification works offline across key rotation; ReportLab avoids HTML/CSS injection and SSRF/file-read risks in WeasyPrint | Keypair generation in local setup -> auto-bootstrapped dev key warning or `.env` key |
| **Rate Limit & Replay Cache** | **Redis 7** (`redis:7-alpine`) | Distributed token-bucket rate limits, JWT `jti` logout denylist, API `/fiduciary-ack` replay nonces | Prevents multi-worker Uvicorn rate-limit bypass and supports stateless worker scaling | Adds lightweight container to Docker Compose |
| **Testing & Infra** | **Pytest, Playwright, axe-core, Docker Compose, GitHub Actions** | Contract tests, webhook/replay tests, WCAG 2.2 checks, E2E 3-min demo verification | Complete quality automation across Python + TS boundaries | CI runtime -> parallel unit vs E2E stages |

---

## 3. PostgreSQL vs. SQLite Development Mode Analysis

| Criterion | PostgreSQL 16 (Primary Target) | SQLite (Evaluated Alternative) | Verdict |
|---|---|---|---|
| **Concurrency & Outbox Locking** | Native `SELECT ... FOR UPDATE SKIP LOCKED` allows simultaneous API requests + background webhook dispatcher | Single-writer file lock causes `database is locked` errors when API, outbox worker, and simulator collide | **PostgreSQL mandatory** |
| **Schema & Type Fidelity** | Native `UUID`, `TIMESTAMPTZ`, `JSONB`, `ENUM`, enforced `ON DELETE RESTRICT` | Stores UUIDs/dates as text, ignores `ON DELETE` unless `PRAGMA foreign_keys=ON` is set per connection | **PostgreSQL mandatory** |
| **Alembic Migrations** | Exact production parity for `pg_catalog`, partial indexes, and `CHECK` constraints | Requires `render_as_batch=True` workarounds and fails on PostgreSQL-specific DDL | **PostgreSQL mandatory** |
| **Utility of SQLite** | — | Useful **only** for pure in-memory unit tests of isolated helper logic if no DB concurrency is tested | **Not for dev/demo/CI DB** |

---

## 4. Deployment Architecture

### Local Hackathon & Judge Demo Topology (Docker Compose)

```mermaid
flowchart LR
    DevBrowser["Developer / Judge Browser\nlocalhost:3000 (Citizen)\nlocalhost:3001 (Admin)"]

    subgraph DockerNetwork["Docker Compose Bridge Network (aether-net)"]
        CWeb["citizen-web\nNext.js :3000"]
        AWeb["admin-web\nNext.js :3001"]
        Core["api\nFastAPI :8000"]
        Sim["fiduciary-simulator\nFastAPI :8001"]
        PG[("postgres\nPostgreSQL 16 :5432")]
        Redis[("redis\nRedis 7 :6379")]
    end

    GeminiCloud["Google Gemini API\nHTTPS Outbound Only"]

    DevBrowser --> CWeb
    DevBrowser --> AWeb
    CWeb -->|"HTTPS / REST"| Core
    AWeb -->|"HTTPS / REST + RBAC"| Core
    Core -->|"DB Role: aether_app"| PG
    Core -->|"Rate Limits / JTI / ACK Nonces"| Redis
    Sim -->|"DB Role: sim_app (schema: simulator)"| PG
    Core <-->|"http://fiduciary-simulator:8001"| Sim
    Core -->|"HTTPS + GEMINI_API_KEY"| GeminiCloud
```

### Cloud Production-Preview Topology (Recommended for Hackathon Submission)
* **`apps/citizen-web` & `apps/admin-web`:** Deployed as **two separate Vercel projects** (zero shared runtime, distinct domains `citizen.aether27.demo` and `admin.aether27.demo`), receiving only `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_APP_MODE=prototype`.
* **`services/api` & `services/fiduciary-simulator`:** Deployed as two isolated containerized FastAPI services (Render / Fly.io / Railway / Cloud Run) with mutual HTTPS webhook URLs and environment-injected secrets.
* **PostgreSQL 16:** Managed PostgreSQL (Neon / Supabase / Render Postgres) with separate schemas (`public` vs `simulator`) and distinct least-privilege DB roles (`aether_app` cannot `UPDATE`/`DELETE` `audit_events` or access `simulator` schema; `sim_app` cannot access `public` schema).

---

## 5. Environment Variable Boundary (No Real Secrets Committed)

| Variable | Service(s) | Sensitivity | Purpose |
|---|---|---|---|
| `DATABASE_URL` | `services/api` | Secret | PostgreSQL connection string (`aether_app` role) |
| `SIMULATOR_DATABASE_URL` | `services/fiduciary-simulator` | Secret | Isolated `simulator` schema connection (`sim_app` role) |
| `REDIS_URL` | `services/api` | Secret | Redis 7 URL for rate limits, `jti` denylist & ACK replay nonces |
| `PHONE_PEPPER_KEY_V1` | `services/api` | Secret (Critical) | 256-bit HMAC pepper for `users.phone_hash` |
| `PAIRWISE_SUBJECT_KEY` | `services/api` | Secret (Critical) | 256-bit HMAC key deriving per-fiduciary `pairwise_subject_id` |
| `CITIZEN_JWT_SIGNING_SECRET` | `services/api` | Secret (Critical) | HS256 signing key for Citizen JWT (`aud: aether-citizen`) |
| `ADMIN_JWT_SIGNING_SECRET` | `services/api` | Secret (Critical) | Distinct HS256 signing key for Admin RBAC JWT (`aud: aether-admin`) |
| `RECEIPT_ED25519_PRIVATE_KEY` | `services/api` | Secret (Critical) | PEM/hex private key for signing export receipts (`key_id` versioned) |
| `RECEIPT_ED25519_PUBLIC_KEYS_JSON` | `services/api` | Public Verify Map | JSON map `{key_id: public_key}` exported for multi-key offline verification |
| `AUDIT_ANCHOR_WORM_URI` | `services/api` | Config | Optional independent append-only anchor sink (WORM bucket/local mirror) for `audit_hash_roots` |
| `WEBHOOK_OUTBOUND_KEYS_RELIANCE` / `_BEST` / `_TATA` | `services/api` + `fiduciary-simulator` | Secret (Per-Tenant Outbound) | JSON keyring `{kid: secret}` for Consent Manager → Fiduciary signatures |
| `WEBHOOK_INBOUND_KEYS_RELIANCE` / `_BEST` / `_TATA` | `services/api` + `fiduciary-simulator` | Secret (Per-Tenant Inbound) | JSON keyring `{kid: secret}` for Fiduciary ACK → Consent Manager verification |
| `GEMINI_API_KEY` | `services/api` ONLY | Secret | Google Gemini API key (never in `apps/*`) |
| `GEMINI_MODEL_ID` | `services/api` | Config | Pinned model (`gemini-2.5-flash`) |
| `GEMINI_TIER_MODE` | `services/api` | Config | `hackathon_synthetic_demo \| paid_api \| vertex_zdr` |
| `AI_DPA_VERIFIED` | `services/api` | Config | Fail-closed gate (`true` required for user uploads on `paid_api`/`vertex_zdr`; `false` blocks external user uploads) |
| `OCR_PII_MASKING_ENABLED` | `services/api` | Config | Mandatory `true` (`false` triggers fail-closed `503` on binary/non-preset scans) |
| `CORS_ALLOWED_ORIGINS` | `services/api` | Config | Explicit comma-separated frontend origins (never `*`) |
| `NEXT_PUBLIC_API_BASE_URL` | `citizen-web`, `admin-web` | Public Config | Backend REST API origin |
| `DEMO_MODE_ENABLED` | `services/api`, `citizen-web` | Config (`true` in demo) | Controls 1-click demo login & demo reset (`false` in non-demo envs) |
