# AETHER '27 — Phase 4 Completion Report
**Infrastructure Hardening, Runtime Parity & Integration Validation**

> **Honest Scope Disclosure:** This report cleanly distinguishes **implemented and verified local execution** from **container/daemon checks pending Docker, PostgreSQL 16, Redis 7, and Tesseract binaries** (all absent on the local Windows workstation). No unexecuted container or remote API test is reported as having run locally.

---

## 1. Environment & Project Audit Findings (`2027-01-02`)
- **Host Workstation Tools Verified:** `Python 3.12.10`, `Node v26.13.0`, `npm 11.20.0`, `gh` CLI wrapper, `winget`, `wsl.exe` (no Linux distro installed).
- **Missing Host Infrastructure:** `docker`, `psql` (PostgreSQL), `redis-server`, and `tesseract` binaries are **not installed** on PATH or under `C:\Program Files\`. No privileged OS installations were attempted.
- **Latent Phase 3 Parity Defects Uncovered & Fixed:**
  1. `asyncpg` was missing from `services/api/pyproject.toml`, `services/fiduciary-simulator/pyproject.toml`, and `services/fiduciary-simulator/Dockerfile` despite `postgresql+asyncpg://` URLs in `docker-compose.yml`.
  2. `services/api/app/main.py` attempted `Base.metadata.create_all` whenever `APP_ENV=local`, which would fail under PostgreSQL least-privilege role `aether_app`. Fixed to run `create_all` only on `sqlite`, delegating PostgreSQL DDL strictly to the owner `migrate` service (`alembic upgrade head`).
  3. `infra/postgres/init/01_roles_and_schemas.sql` hardcoded dev passwords instead of binding `${AETHER_APP_PASSWORD}` / `${SIM_APP_PASSWORD}` and did not revoke `sim_app` access on `public`. Replaced cleanly with LF-enforced `infra/postgres/init/01_roles_and_schemas.sh` using `\gexec` + `.gitattributes`.
  4. `docker-compose.yml` previously published PostgreSQL `5432` and Redis `6379` ports publicly, disabled Redis AOF persistence (`--appendonly no`), used wrong build contexts (`./apps/citizen-web` vs repo root `.`), lacked an explicit `migrate` one-shot service, and lacked an `outbox-worker` process.
  5. `services/api/Dockerfile` installed only `tesseract-ocr-eng` (missing `hin` and `mar`), and `pii_guard.py` lacked runtime Tesseract bounding-box image redaction.
  6. `SecurityStore` did not raise an explicit fail-closed HTTP `503` when real Redis dropped after startup (`REDIS_MEMORY_FALLBACK=false`).

---

## 2. Phase 4 Hardening & Parity Deliverables
- **PostgreSQL 16 & Multi-Worker Outbox:**
  - Added `asyncpg>=0.30.0`, atomic `SELECT ... FOR UPDATE SKIP LOCKED` delivery claims in `claim_due_deliveries()` and `dispatch_single_delivery()` ([webhooks/service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/webhooks/service.py)), standalone worker [worker.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/worker.py) with SIGTERM/SIGINT graceful shutdown & Redis heartbeats, PG advisory lock (`pg_advisory_xact_lock`) inside idempotent `seed_demo_data()`, and tightened migrations `0002` / `0003`.
  - Added PG16 integration suite ([test_postgres_and_outbox_integration.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/tests/test_postgres_and_outbox_integration.py)) testing clean migrations, `aether_app` / `sim_app` isolation, immutability triggers, rollback safety, and concurrent `SKIP LOCKED` claims.
- **Redis 7 Fail-Closed Security:**
  - Updated [security.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/security.py) to raise HTTP `503 REDIS_SECURITY_BACKEND_UNAVAILABLE` whenever real Redis fails on JTI denylist, replay nonce, rate limiting, or idempotency operations, and forbade `REDIS_MEMORY_FALLBACK=true` in `production`.
- **Docker Compose & Secret Hygiene:**
  - Hardened [docker-compose.yml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docker-compose.yml) (internal `aether_net`, Redis AOF persistence + `redis_data`, `migrate`, `outbox-worker`, non-root `simuser`, `/api/ready` & `/ready` healthchecks), optional [docker-compose.dev-ports.yml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docker-compose.dev-ports.yml), and [generate_dev_env.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/scripts/generate_dev_env.py).
- **Tesseract OCR & Observability:**
  - Added `tesseract-ocr-hin` and `tesseract-ocr-mar` to [services/api/Dockerfile](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/Dockerfile), implemented bounding-box pixel masking + text scrubbing (`ocr_and_redact_image_in_ram()`) in [pii_guard.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/pii_guard.py), wired `X-Correlation-ID` JSON PII-redacted logging ([logging.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/logging.py)), and exposed `/api/ready` & `/ready`.
- **CI Integration Validation:**
  - Extended [.github/workflows/ci.yml](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/.github/workflows/ci.yml) with real `postgres:16-alpine`, `redis:7-alpine`, `tesseract-ocr` (`eng+hin+mar`), Docker Compose build/boot/restart-recovery, and containerized Playwright E2E jobs.

---

## 3. Local Verification vs Pending Container Execution

| Gate | Local Execution Status | Remote CI / Docker Execution Status |
|---|---|---|
| OpenAPI 3.1 (`validate_openapi.py`) | **PASSED** (`28` paths, `34` schemas, `47` `$ref`s) | Configured in CI (`backend-fast`) |
| Python Lint (`ruff check`) | **PASSED** (`0` issues) | Configured in CI (`backend-fast`) |
| Unit + Fail-Closed Redis/OCR + Core Security Pytest (`services/api/tests`) | **18 passed, 3 skipped, 0 failed** (SQLite + FakeRedis + mocked Redis outage/OCR + `/api/ready`) | Configured in CI (`backend-fast` + `postgres-redis-ocr-integration`) |
| PG16 Migrations, Roles, `SKIP LOCKED`, Live Redis 7 & Live Tesseract Binary | **3 skipped locally** (`docker`/`psql`/`redis-server`/`tesseract` absent on host) | **Configured & automated** in CI (`postgres-redis-ocr-integration`) |
| Docker Compose Multi-Service Stack Build, Restart Recovery & Browser E2E | **Cannot execute locally** (Docker absent) | **Configured & automated** in CI (`docker-compose-e2e`) + documented in `docs/operations/INFRASTRUCTURE_AND_RUNBOOK.md` |
| External Live Gemini API (`AI_DPA_VERIFIED=true`) | Remains **fail-closed offline** without credentials | Synthetic presets + mocked Gemini verified |
