# Phase 5C Integration Reliability & Operational Resilience Architecture

**Document Status:** Phase 5C Operational Architecture  
**Last Updated:** 2027-01-02  
**Prototype Boundary:** Demonstrates resilient engineering patterns for AETHER '27 (unregistered Consent Manager prototype; simulated fiduciaries only). Operating targets below are **internal demonstration engineering objectives**, not contractual SLAs.

---

## 1. Failure Isolation & Core Non-Blocking Guarantees

Every external subsystem is isolated from citizen consent decisions and Rule 4 audit logging:

1. **Core Consent Lifecycle (`POST /api/consents/toggle`, `POST /api/consents/delete-request`):**
   - Commits `UserConsent`, immutable `AuditEvent`, `ConsentReceipt`, and `WebhookDelivery` outbox rows inside a single atomic ACID database transaction before any outbound HTTP call runs.
   - Outbox dispatch, fiduciary simulator downtime, external GCS WORM storage latency, or AI scanner circuit opening **never roll back** or block a citizen's consent grant, withdrawal, or Section 7(a) cessation indication.
2. **Audit Checkpointing & Anchoring Isolation:**
   - Verified ACKs commit consent state (`apply_verified_ack`) BEFORE `anchor_user_hash_root()` seals global Merkle leaves in a separate transaction wrapped in `try/except/rollback` ([webhooks/service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/webhooks/service.py), [webhooks/router.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/webhooks/router.py)).
   - PostgreSQL `FOR NO KEY UPDATE` on parent `users` rows avoids lock-order deadlocks with concurrent `outbox-worker` leaf insertions (`FOR KEY SHARE` FK checks).

---

## 2. Subsystems & Resilience Controls

### A. Shared Circuit Breakers, Bulkheads & PII-Redacted Telemetry ([resilience.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/resilience.py))
- **`CircuitBreaker`**: Closed -> Open after `threshold` transient failures -> Half-Open single-probe after `cooldown_seconds` -> Closed on probe success. Shared identically across Gemini AI, Webhook Simulator dispatch, and External GCS WORM anchoring.
- **`WebhookCircuitRegistry`**: Independent per-fiduciary `CircuitBreaker` + `asyncio.Semaphore(WEBHOOK_CONCURRENCY_PER_FIDUCIARY)` bulkhead for `reliance`, `best`, and `tata`. An outage at Reliance cannot saturate connections or starve BEST or Tata deliveries.
- **`RuntimeTelemetry`**: Bounded in-memory counters (`api_errors_total`, webhook ACK/retry/DLQ/lease-recovery counts, average latencies, anchor failures/lease recoveries, AI errors) plus a 25-entry `recent_failures` ring buffer passed through `sanitize_log_text()` (never stores phone numbers, Aadhaar, PAN, private keys, or secrets).

### B. Transactional Webhook Outbox ([webhooks/service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/webhooks/service.py))
- **Atomic Claiming:** Worker batches claim due `PENDING` / `RETRYING` rows with PostgreSQL `SELECT ... FOR UPDATE SKIP LOCKED` ordered by `(next_retry_at, created_at)`.
- **Stale Lease Recovery:** `reclaim_stale_dispatched_deliveries()` reclaims `DISPATCHED` rows idle beyond `WEBHOOK_DISPATCH_LEASE_SECONDS` (default `30s`) back to `RETRYING` (`STALE_DISPATCH_LEASE_RECOVERED`) or transitions exhausted rows to `FAILED_DLQ` (`STALE_LEASE_EXHAUSTED`).
- **Crash-Safe At-Least-Once Idempotent Delivery:** Every HTTP attempt rotates `X-Webhook-Id` (fresh per-attempt replay nonce) while keeping `Idempotency-Key` invariant. If the worker crashes after simulator commit and reclaims the stale lease, the simulator recognizes `Idempotency-Key` without failing `409 REPLAY_DETECTED` and returns the cached signed ACK, settling the Consent Manager once without duplicate `AuditEvent` transitions.
- **Retry Classification & `429 Retry-After`:** Retries `408`, `429` (honoring `Retry-After` capped at `60s`), `5xx`, timeouts (`WEBHOOK_CONNECT_TIMEOUT_SECONDS=2.0`, `WEBHOOK_READ_TIMEOUT_SECONDS=8.0`), and transport failures with bounded exponential backoff + jitter (`compute_backoff_seconds`). Permanent `400`/`401`/`403`/`404`/`422` failures move immediately to `FAILED_DLQ` (`WEBHOOK_FAILED_DLQ`).
- **Open-Circuit Deferral:** During `run_outbox_cycle`, deliveries targeting an `OPEN` fiduciary circuit are deferred past `cooldown_remaining_s` without burning `attempt_count`.
- **Audited Manual DLQ Retry:** `POST /api/admin/webhooks/{delivery_id}/retry` (`AUDITOR` or `ADMIN`) records an immutable `ADMIN_WEBHOOK_DLQ_RETRY` event on the audit chain and behaves idempotently if already `ACKNOWLEDGED`.

### C. External Audit Anchor Worker ([audit/service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/audit/service.py))
- **Stale Claim Recovery:** `reclaim_stale_anchor_deliveries()` resets `EXTERNAL_WORM_CLAIMED` items older than `AUDIT_ANCHOR_LEASE_SECONDS` (`45s`) back to `EXTERNAL_WORM_PENDING` (or `ANCHOR_FAILED` if `max_attempts` exhausted).
- **Failure Separation:**
  - `AuditAnchorConfigurationError` (missing creds, 403 IAM, missing/unlocked retention) fails fast to `ANCHOR_FAILED` without retry storms.
  - `AuditAnchorVerificationError` (digest mismatch, equivocation, generation mismatch) moves to `ANCHOR_VERIFICATION_FAILED`.
  - `AuditAnchorTransientError` (timeout, 429, 5xx) retries with jittered backoff and trips the anchor `CircuitBreaker` (`AUDIT_ANCHOR_CIRCUIT_THRESHOLD=3`, cooldown `60s`).

### D. PostgreSQL 16 & Redis 7 Resilience ([session.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/db/session.py), [security.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/security.py))
- **PostgreSQL Pool & Timeouts:** `pool_size=10`, `max_overflow=10`, `pool_timeout=5.0s`, `pool_recycle=900s`, `pool_pre_ping=True`, and session `statement_timeout=8000ms` / `command_timeout=9.0s`.
- **Redis Fail-Closed Pooling & Recovery:** When `REDIS_MEMORY_FALLBACK=false`, `SecurityStore` uses `max_connections=32`, `health_check_interval=15`, `retry_on_timeout=True`, fails closed with HTTP `503 REDIS_SECURITY_BACKEND_UNAVAILABLE` during Redis outages (never silently falling back to `FakeRedis`), and reconnects transparently once Redis resumes.

### E. AI Provider Isolation ([providers.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/providers.py))
- Enforces `ProviderPolicyGate`, `ai_request_timeout_seconds=15.0`, concurrency semaphore (`ai_concurrency_limit=4`), transient-only retries (`ai_max_retries=2`), and `CircuitBreaker` (`3` failures -> `60s` cooldown). Synthetic preset screening, dashboard, consents, webhooks, and audit exports remain fully operational during AI outages.

---

## 3. Health Distinctions & Prototype Service Objectives

| Signal / Endpoint | Healthy Behavior | Degraded / Outage Behavior |
|---|---|---|
| `GET /api/health` | `status: "ok"`, core DB & Redis connected | `status: "degraded"` + `degraded_reasons` list (never leaks secrets/PII) |
| `GET /api/ready` | HTTP `200`, `ready: true`, `status: "ready"` | HTTP `200` `status: "degraded"` when simulator/AI/anchor degraded; **HTTP `503` `status: "not_ready"`** when PostgreSQL or strict Redis is unreachable |
| `GET /api/admin/system/resilience` | Full dependency latencies, worker heartbeat age, queue/DLQ depth, circuit states, redacted failures (`DPO_VIEWER`/`AUDITOR`/`ADMIN`) | Exposes exact degraded reason codes and actionable DLQ/anchor failure counts |

**Demonstration Engineering Targets (non-contractual):**
- `/api/health` and `/api/ready` respond `< 2s` under test load.
- Zero duplicate `WITHDRAWAL_ACKNOWLEDGED` / `SEC7A_CESSATION_ACKNOWLEDGED` transitions across crashes and retries.
- Zero loss of committed consent transitions or audit events during simulator, GCS, or AI outages.
- Transient simulator outage recovers automatically upon simulator restart without manual DB edits.
