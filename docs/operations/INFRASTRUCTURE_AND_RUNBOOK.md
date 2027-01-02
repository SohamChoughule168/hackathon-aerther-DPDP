# AETHER '27 — Infrastructure Architecture & Operational Runbook (Phase 4)

> **Scope Statement:** This runbook covers the reproducible containerized runtime (PostgreSQL 16, Redis 7, FastAPI API, Outbox Worker, Fiduciary Simulator with English/Hindi/Marathi Tesseract OCR, Next.js Citizen & Admin frontends) alongside Windows PowerShell standalone fallback operations. AETHER '27 remains an **unregistered hackathon prototype** with software simulators only.

---

## 1. Service & Network Topology

```text
docker-compose.yml (bridge network: aether_net)
 ├── postgres (postgres:16-alpine)      [internal port 5432 ONLY; volume pg_data]
 ├── redis    (redis:7-alpine AOF)      [internal port 6379 ONLY; volume redis_data]
 ├── migrate  (one-shot Alembic owner)  [runs `alembic upgrade head` -> exits 0]
 ├── fiduciary-simulator (:8001)        [DB role `sim_app`, schema `simulator`]
 ├── api      (:8000)                   [DB role `aether_app`, schema `public`, OCR eng+hin+mar]
 ├── outbox-worker (background)         [runs `python -m app.worker` using `FOR UPDATE SKIP LOCKED`]
 ├── citizen-web (:3000)                [proxies `/api/*` -> `http://api:8000`]
 └── admin-web   (:3001)                [proxies `/api/*` -> `http://api:8000`]
```

### Security & Isolation Boundaries
1. **No Public DB / Redis Ports:** Neither `postgres` nor `redis` publishes ports to the host in `docker-compose.yml`. Use `-f docker-compose.yml -f docker-compose.dev-ports.yml` only for local loopback debugging (`127.0.0.1`).
2. **PostgreSQL Least-Privilege Roles ([01_roles_and_schemas.sh](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/infra/postgres/init/01_roles_and_schemas.sh)):**
   - `postgres` (owner): executes DDL and Alembic migrations (`0001`–`0003`) via `migrate` service before `api` starts.
   - `aether_app`: holds `SELECT, INSERT` on append-only tables (`audit_events`, `consent_notices`, `consent_receipts`, `audit_hash_roots`) protected by DB `BEFORE UPDATE`/`BEFORE DELETE` triggers (`prevent_append_only_mutation()`), plus `USAGE` on `public` and zero access to schema `simulator`.
   - `sim_app`: holds access strictly within `simulator.*` schema; explicitly denied (`REVOKE ALL`) access to `public.*` citizen records.
3. **Fail-Closed Redis 7 Controls:**
   - Enabled in Compose via `REDIS_MEMORY_FALLBACK=false` with `--appendonly yes --appendfsync everysec` persisted on `redis_data`.
   - If Redis becomes unreachable when `REDIS_MEMORY_FALLBACK=false`, JWT `jti` logout checks, webhook nonce replay claims, idempotency lookups, and distributed rate limits fail closed with HTTP `503 REDIS_SECURITY_BACKEND_UNAVAILABLE`.
4. **Tesseract OCR Runtime:**
   - Installed inside `services/api/Dockerfile` with `tesseract-ocr`, `tesseract-ocr-eng`, `tesseract-ocr-hin`, and `tesseract-ocr-mar`.
   - Executed strictly in RAM (`pytesseract.image_to_data`), redacting bounding boxes (`ImageDraw.rectangle`) for Aadhaar, VID, PAN, phone, IFSC, bank account, UPI, and email patterns across Latin and Devanagari numerals (`०-९`) prior to external Gemini submission. Refuses (`503 AI_PRIVACY_GUARD_UNAVAILABLE`) when `OCR_PII_MASKING_ENABLED=false` or `tesseract` binary is absent.

---

## 2. Startup & Lifecycle Procedures (Docker Compose)

```powershell
# 1. Generate unique cryptographic local secrets (never commit .env)
.\.venv\Scripts\python.exe .\scripts\generate_dev_env.py

# 2. Validate Compose syntax and build all images
docker compose config --quiet
docker compose build

# 3. Start dependencies, wait for migration completion, API readiness, and UIs
docker compose up -d

# 4. Inspect service health & readiness endpoints
docker compose ps
curl.exe -s http://localhost:8001/ready
curl.exe -s http://localhost:8000/api/ready
```

### Graceful Stop & Persistence Reset

```powershell
# Stop containers cleanly preserving pg_data and redis_data volumes
docker compose down

# Full wipe including persistent Postgres and Redis volumes (non-production reset only)
docker compose down -v
```

---

## 3. Observability & Health Endpoints

| Endpoint / Artifact | Purpose | Expected Healthy Output |
|---|---|---|
| `GET /api/health` | Basic liveness + DB/Redis mode disclosure | `{"status":"ok","database":"postgresql","redis":"redis-7",...}` (or `"sqlite"` / `"memory-fallback (dev/test only)"`) |
| `GET /api/ready` | Deep readiness gate (`503` if DB or strict Redis unreachable) | `{"ready":true,"database":"postgresql","redis":"redis-7","worker_heartbeat":{...},"simulator":"ok","ocr_masking_enabled":true,...}` |
| `GET /ready` (`:8001`) | Simulator DB readiness check | `{"ready":true,"database":"ok","service":"fiduciary-simulator"}` |
| `X-Correlation-ID` Header | Request tracing propagated end-to-end across HTTP responses & JSON logs | UUIDv4 echoed/generated per request |
| Structured Logs | JSON log lines with `PIIRedactingFilter` | Zero raw Aadhaar/PAN/phone/JWT secrets emitted |

---

## 4. Operational Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `api` exits waiting for DB privileges | `migrate` did not run or `.env` DB passwords changed after volume creation | Run `docker compose run --rm migrate`; if DB volume already exists with old role passwords, recreate with `docker compose down -v` or re-run `01_roles_and_schemas.sh`. |
| HTTP `503 REDIS_SECURITY_BACKEND_UNAVAILABLE` | `REDIS_MEMORY_FALLBACK=false` and `redis` container stopped or unreachable | Check `docker compose ps redis` / `docker compose restart redis`; security controls fail closed by design. |
| HTTP `503 AI_PRIVACY_GUARD_UNAVAILABLE` | `OCR_PII_MASKING_ENABLED=false` or `tesseract` language packs missing | Set `OCR_PII_MASKING_ENABLED=true` inside API container; verify `tesseract --list-langs` includes `eng`, `hin`, `mar`. |
| HTTP `503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET` | Custom upload attempted in `hackathon_synthetic_demo` / `AI_DPA_VERIFIED=false` | Expected fail-closed behavior; use curated synthetic presets or supply paid/ZDR Gemini credentials with `AI_DPA_VERIFIED=true`. |
| Outbox deliveries stuck in `PENDING` / `FAILED_DLQ` | Simulator down, `force_503` active, or key revoked (`KEY_COMPROMISE_QUARANTINED`) | Inspect `GET /api/ready` for `worker_heartbeat` and `/admin` deliveries table; clear fault toggle and trigger `AUDITOR`/`ADMIN` DLQ retry. |
