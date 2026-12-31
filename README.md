# AETHER '27 — Citizen-First DPDP Consent Manager ("UPI for Personal Data")

> **IMPORTANT HONESTY & PROTOTYPE DISCLOSURE**
> - This repository is an **Aether '27 hackathon prototype**, **NOT** a registered Consent Manager under Rule 4 / First Schedule of India's DPDP Rules, 2025.
> - **Reliance (Jio/Retail)**, **BEST (Transit/Power)**, and **Tata (Neu/Power)** integrations are **isolated software webhook simulators** (`services/fiduciary-simulator/`). No live corporate databases or external networks are connected.
> - Consent withdrawal halts **Consent-based** processing (`CONSENT`), not statutory obligations (`SEC_7E_LEGAL_DUTY`, tax, or utility holds), and simulated deletion acknowledgements do not claim physical erasure inside third-party systems.

---

## Repository Architecture

```text
apps/
  citizen-web/          # Citizen Next.js 15 App (Port 3000) — Screens 1-4, EN/HI/MR, React Flow
  admin-web/            # Supporting DPO / Auditor Console (Port 3001) — RBAC, zero PII
services/
  api/                  # FastAPI Consent Manager Core (Port 8000) — Alembic, Hash Chain, AI Gate
  fiduciary-simulator/  # Multi-tenant Reliance/BEST/Tata Simulator (Port 8001)
packages/
  shared-types/         # Canonical TypeScript interfaces matching docs/api/openapi.yaml
infra/
  postgres/init/        # Least-privilege PG16 role bootstrap (aether_app vs sim_app)
scripts/
  validate_openapi.py   # PyYAML + openapi-spec-validator + $ref checker
docs/                   # Complete Phase 2 + 2.1 architecture, ERD, OpenAPI 3.1, DPDP legal research
```

---

## Startup Commands on Windows PowerShell

### Option A — Local Standalone Mode (Recommended when Docker / PostgreSQL / Redis are not installed)

Open **four separate PowerShell terminals** (or run in background) from the repository root:

**1. Setup Python & Node dependencies (one-time):**
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .\services\api[dev]
.\.venv\Scripts\python.exe -m pip install -e .\services\fiduciary-simulator
Push-Location apps\citizen-web; npm install; Pop-Location
Push-Location apps\admin-web; npm install; Pop-Location
```

**2. Terminal 1 — Fiduciary Simulator (`http://localhost:8001`):**
```powershell
Push-Location services\fiduciary-simulator
$env:SIMULATOR_DATABASE_URL="sqlite+aiosqlite:///./simulator_local.db"
$env:API_CALLBACK_URL="http://127.0.0.1:8000/api/webhooks/fiduciary-ack"
..\..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8001
```

**3. Terminal 2 — Consent Manager Core API (`http://localhost:8000`):**
```powershell
Push-Location services\api
$env:APP_ENV="local"
$env:DEMO_MODE_ENABLED="true"
$env:DATABASE_URL="sqlite+aiosqlite:///./aether_local.db"
$env:REDIS_MEMORY_FALLBACK="true"
$env:FIDUCIARY_SIMULATOR_BASE_URL="http://127.0.0.1:8001"
..\..\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

**4. Terminal 3 — Citizen Web App (`http://localhost:3000`):**
```powershell
Push-Location apps\citizen-web
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8000"
npm run dev
```

**5. Terminal 4 — Supporting DPO / Auditor Admin Console (`http://localhost:3001`):**
```powershell
Push-Location apps\admin-web
$env:NEXT_PUBLIC_API_BASE_URL="http://127.0.0.1:8000"
npm run dev
```

### Option B — Full Docker Compose (PostgreSQL 16 + Redis 7 + All Services)
Requires Docker Desktop running cleanly:
```powershell
Copy-Item .env.example .env
# Edit .env with unique dev passwords and secrets before launching
docker compose up --build -d
docker compose exec api alembic upgrade head
```

---

## Automated Verification Suite

```powershell
# 1. OpenAPI 3.1 YAML + $ref verification
.\.venv\Scripts\python.exe .\scripts\validate_openapi.py

# 2. FastAPI + Alembic + Simulator + Security + AI Privacy Pytest suite
Push-Location services\api
..\..\.venv\Scripts\pytest.exe -v tests
Pop-Location

# 3. TypeScript & Next.js production builds
Push-Location apps\citizen-web; npm run typecheck; npm run build; Pop-Location
Push-Location apps\admin-web; npm run typecheck; npm run build; Pop-Location

# 4. Playwright E2E + axe-core WCAG 2.2 AA accessibility suite (requires live servers on 8001, 8000, 3000)
Push-Location apps\citizen-web
npx playwright test
Pop-Location
```

---

## Key Architecture & Security Safeguards

- **Data-Blind Storage:** Raw mobile numbers, Aadhaar, PAN, bank accounts, and GPS histories are never persisted in PostgreSQL/SQLite. Phone lookup uses keyed `HMAC-SHA-256`; partner notifications use pairwise `HMAC-SHA-256` tokens.
- **DPDP Act 2023 Section 6 vs Section 7(a) & Orthogonal Retention:** Distinguishes `processing_basis` (`CONSENT` vs `LEGITIMATE_USE` + subground), `service_criticality`, `retention_constraint`, and 5 independent lifecycle axes (`consent_status`, `processing_status`, `deletion_status`, `retention_status`, `webhook_delivery_status`). Citizens can exercise Section 7(a) `INDICATE_NON_CONSENT` on `SEC_7A_VOLUNTARY` processing (`CHALO_BEST_BUS_PASS`), while `STATUTORY_RETENTION_HOLD` (`JIO_TELECOM_KYC`, `BEST_ELECTRICITY_BILLING`, `TATA_POWER_BILLING`) blocks premature erasure (`422 DELETION_BLOCKED_BY_LEGAL_HOLD`).
- **Rule 4 Verifiable Ledger:** Per-user SHA-256 hash chain protected by DB triggers preventing `UPDATE`/`DELETE`, Ed25519 receipt signatures, signed checkpoint roots in `audit_hash_roots` (labeled `SIMULATED_LOCAL` without external WORM), and 7-year versioned `consent_notices` retrieval + ReportLab PDF export.
- **Directional `kid` Webhooks:** Separate per-fiduciary `OUTBOUND` and `INBOUND` HMAC-SHA-256 keyrings with `±300s` replay protection, nonce caching, idempotency conflict rejection (`409`), backoff retries, and instant key revocation (`401 KEY_REVOKED`).
- **Fail-Closed AI Scanner:** Bounded 5 MiB RAM uploads, EXIF stripping, PDF script rejection, Latin + Devanagari PII scrubbing (`[REDACTED_AADHAAR]`, `[REDACTED_PAN]`, `[REDACTED_PHONE]`), `<untrusted_notice_document doc_nonce=...>` prompt-injection isolation, and strict HTTP `503` fail-closed refusal if `AI_DPA_VERIFIED=false` or `OCR_PII_MASKING_ENABLED=false` for custom user files. AI scans produce `DRAFT_REVIEW_ONLY` cards and never modify live consent states.

---

## Known Limitations

1. Live PostgreSQL 16 and Redis 7 container execution was not run on the local development machine because Docker Engine, `psql`, and `redis-server` binaries were absent; local standalone execution exercises the exact SQLAlchemy schema, triggers, and Redis client interface using SQLite (`aiosqlite`) and `FakeRedis`.
2. Production external WORM ledger anchoring (`audit_hash_roots`) and Tesseract binary OCR (`OCR_PII_MASKING_ENABLED=true`) run in simulated/fail-closed local mode until deployed inside Docker/cloud infrastructure.
3. Statutory scope covers English, Hindi, and Marathi in prototype demo mode rather than all 22 Eighth Schedule languages.
