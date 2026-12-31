# Component Design & Lifecycle Engines — AETHER '27

**Owner:** `aether-architect`, `backend-engineer`, `admin-console-engineer`
**Date:** 31 December 2026
**Status:** Phase 2 Detailed Component Specification

---

## 1. Repository & Module Layout (Target Phase 3 Structure)

```text
hackathon project/
├── apps/
│   ├── citizen-web/                    # Citizen MVP (4 screens only)
│   │   ├── src/app/
│   │   │   ├── page.tsx                # Screen 1: My Data Footprint
│   │   │   ├── fiduciaries/[fid]/page.tsx  # Screen 2: Company Detail View
│   │   │   ├── scanner/page.tsx        # Screen 3: AI Notice & Screenshot Scanner
│   │   │   └── history/page.tsx        # Screen 4: Consent History & Export
│   │   ├── src/components/
│   │   │   ├── ui/                     # Local Radix + Tailwind primitives (no blocked shadcn CLI)
│   │   │   ├── footprint/              # Health score ring, fiduciary cards, risk filters
│   │   │   ├── fiduciary/              # React Flow mini-graph, purpose cards, withdraw modal
│   │   │   ├── scanner/                # Dropzone, redaction notice, draft review card
│   │   │   └── history/                # Timeline, receipt verifier, JSON/PDF export triggers
│   │   ├── src/locales/{en,hi,mr}.json # Verified EN/HI/MR message bundles
│   │   └── src/lib/api-client.ts       # Typed fetch client (uses cookies, zero secrets)
│   └── admin-web/                      # Supporting DPO/Auditor Console (separate app)
│       ├── src/app/
│       │   ├── page.tsx                # Fiduciary Simulator Health & Latency
│       │   ├── webhooks/page.tsx       # Webhook Outbox & DLQ Retry Manager
│       │   ├── audit/page.tsx          # Pseudonymous Hash-Chain & Receipt Verifier
│       │   └── demo-controls/page.tsx  # Fault Injection & Seed Reset (ADMIN only)
│       └── src/lib/admin-client.ts     # RBAC admin API client
├── packages/
│   └── shared-types/                   # Canonical TS interfaces + JSON Schema / OpenAPI generated types
├── services/
│   ├── api/                            # FastAPI Consent Manager Engine
│   │   └── app/
│   │       ├── core/                   # config, security (HMAC, Ed25519, JWT), pii_guard, logging
│   │       ├── db/                     # SQLAlchemy 2.0 models, session, alembic/
│   │       ├── modules/
│   │       │   ├── auth/               # Demo login + session ownership dependencies
│   │       │   ├── dashboard/          # Screen 1 aggregation + Privacy Health Score engine
│   │       │   ├── consents/           # State machine + toggle + delete-request + outbox enqueue
│   │       │   ├── webhooks/           # Outbox dispatcher + inbound fiduciary-ack verification
│   │       │   ├── audit/              # Hash-chain writer + verifier + JSON/PDF export generator
│   │       │   ├── ai_scanner/         # Transient file validation + PII scrubber + Gemini client
│   │       │   └── admin/              # RBAC-gated telemetry, DLQ retry, demo seed reset
│   │       └── main.py
│   └── fiduciary-simulator/            # Isolated Multi-Tenant Simulator Service
│       └── app/
│           ├── tenants/                # Reliance, BEST, Tata virtual registries & secrets
│           ├── security/               # Inbound HMAC verify, timestamp check, nonce cache, idempotency
│           ├── state_machine/          # Virtual record lifecycle: ACTIVE -> PAUSED -> DELETED / HOLD
│           ├── fault_injection/        # Configurable 503/timeout/bad-sig switches for demo/QA
│           └── main.py
└── docs/                               # Phase 2 Specifications & Blueprints
```

---

## 2. Multi-Dimensional Consent Lifecycle Engine (`services/api/modules/consents`)

Per `consent-lifecycle-engineering` and `retention-separation`, consent is **never** a boolean. Every `user_consents` record tracks **four orthogonal state attributes**, paired with `audit_events` / `webhook_deliveries` tracking **delivery state**:

### 2.1 Five Orthogonal State Dimensions

| Dimension | Allowed Enum Values | Owner | Meaning |
|---|---|---|---|
| **1. `consent_status`** | `NOT_GRANTED`, `GRANTED`, `WITHDRAWAL_REQUESTED`, `WITHDRAWN`, `EXPIRED` | Consent Manager | Legal instruction status of the citizen |
| **2. `processing_status`** | `NOT_STARTED`, `ACTIVE`, `PAUSED`, `STOPPED` | Consent Manager (mirroring Fiduciary ACK) | Whether data processing for this purpose is active or halted |
| **3. `deletion_status`** | `NONE`, `ELIGIBLE`, `DELETION_REQUESTED`, `DELETION_ACKNOWLEDGED`, `SIMULATED_DELETED`, `BLOCKED_BY_LEGAL_HOLD` | Consent Manager + Simulator ACK | Erasure workflow status (explicitly separate from withdrawal!) |
| **4. `retention_status`** | `NONE`, `STATUTORY_AUDIT_7YR`, `FIDUCIARY_LEGAL_HOLD`, `EXPIRED_PURGE_ELIGIBLE` | Consent Manager | Legal retention rule applicable to consent audit logs vs fiduciary data |
| **5. `webhook_delivery_status`** | `NOT_APPLICABLE`, `PENDING`, `DISPATCHED`, `RETRYING`, `ACKNOWLEDGED`, `FAILED_DLQ` | Outbox Dispatcher | Delivery/acknowledgement state for the latest transition event |

### 2.2 Consent & Processing State Machine

```mermaid
stateDiagram-v2
    [*] --> NOT_GRANTED : Seeded unconsented optional purpose
    [*] --> GRANTED : Seeded or explicit affirmative grant

    NOT_GRANTED --> GRANTED : Explicit Grant (processing=ACTIVE)
    GRANTED --> WITHDRAWAL_REQUESTED : Citizen 1-Tap Withdraw (optional only)
    WITHDRAWAL_REQUESTED --> WITHDRAWN : Verified HMAC ACK (processing=STOPPED)
    WITHDRAWAL_REQUESTED --> WITHDRAWAL_REQUESTED : Retry on 5xx/Timeout (up to 5x)
    WITHDRAWN --> GRANTED : Citizen explicitly re-grants consent

    note right of WITHDRAWAL_REQUESTED
      Mandatory or Legal Hold purposes
      REJECT withdrawal toggle with 409/422
      and display statutory consequence notice
    end note
```

### 2.3 Separate Deletion & Legal-Hold State Machine

```mermaid
stateDiagram-v2
    NONE --> ELIGIBLE : Consent reaches WITHDRAWN and no active legal hold
    NONE --> BLOCKED_BY_LEGAL_HOLD : Purpose has legal_hold_reason / active hold
    ELIGIBLE --> DELETION_REQUESTED : Citizen clicks Request Data Deletion
    DELETION_REQUESTED --> DELETION_ACKNOWLEDGED : Simulator verifies & confirms erasure
    DELETION_ACKNOWLEDGED --> SIMULATED_DELETED : Simulator state=DELETED (NOT real-world proof)
    DELETION_REQUESTED --> BLOCKED_BY_LEGAL_HOLD : Simulator returns legal hold override
    BLOCKED_BY_LEGAL_HOLD --> ELIGIBLE : Legal hold expires (release audit event)
```

### 2.4 Transition Guard Rules & Invalid Transitions

| Requested Action | Precondition Check | Invalid Transition Response |
|---|---|---|
| `GRANT` (`POST /api/consents/toggle`) | `consent_status IN ('NOT_GRANTED', 'WITHDRAWN', 'EXPIRED')` and explicit citizen confirmation | `409 Conflict` (`ALREADY_GRANTED`) if already `GRANTED` |
| `WITHDRAW` (`POST /api/consents/toggle`) | `consent_purposes.is_mandatory == false` AND `consent_status == 'GRANTED'` | `422 Unprocessable Entity` (`MANDATORY_PURPOSE_CANNOT_WITHDRAW`) if `is_mandatory == true`; `409 Conflict` (`WITHDRAWAL_IN_PROGRESS` / `ALREADY_WITHDRAWN`) otherwise |
| `DELETE_REQUEST` (`POST /api/consents/delete-request`) | `consent_status == 'WITHDRAWN'` AND `processing_status IN ('PAUSED', 'STOPPED')` | `409 Conflict` (`WITHDRAW_BEFORE_DELETION`) if still `GRANTED`; returns structured `422` (`LEGAL_HOLD_ACTIVE`) with `legal_hold_basis` & `legal_hold_expires_at` if legal hold is active (never auto-deletes!) |
| `FIDUCIARY_ACK` (`POST /api/webhooks/fiduciary-ack`) | Valid HMAC-SHA-256 + timestamp ±300s + unused nonce + matching `correlation_id` & `WITHDRAWAL_REQUESTED` / `DELETION_REQUESTED` | `401 Unauthorized` on bad/expired sig; `409` or cached `200` on replay/idempotency; out-of-order late ACK after `WITHDRAWN` logged as idempotent no-op |

### 2.5 Failure Recovery Rules
* **Crash between DB commit and HTTP send:** Impossible to lose webhook because `webhook_deliveries` outbox row is written in the **same ACID transaction** as `user_consents` and `audit_events`. Outbox poller recovers orphaned `PENDING` rows within 2 seconds.
* **Transient Simulator 5xx / Network Timeout:** Outbox transitions delivery to `RETRYING` (`2s -> 8s -> 30s -> 120s -> 300s` with ±20% jitter). `user_consents.consent_status` remains `WITHDRAWAL_REQUESTED` and `processing_status = PAUSED` (optimistically pending confirmation) until verified ACK arrives.
* **Exhausted Retries (5 attempts):** Delivery moves to `FAILED_DLQ`. Privacy Health Score applies `-5` friction penalty; Citizen History shows transparent retry failure badge; Admin Console allows DPO/Operator to inspect error code and trigger a safe idempotent replay (`POST /api/admin/webhooks/{delivery_id}/retry`).

---

## 3. Fiduciary Simulator Architecture (`services/fiduciary-simulator`)

### 3.1 Multi-Tenant Isolation
A single FastAPI service hosts three logically isolated tenant registries keyed by `{company} ∈ {reliance, best, tata}`:
* **Reliance Simulator (`reliance`):** Jio / Retail ecosystem; distinct webhook secret `WEBHOOK_SECRET_RELIANCE`; tenant schema filter `tenant_slug = 'reliance'`.
* **BEST Simulator (`best`):** Mumbai Transit / Power utility; distinct secret `WEBHOOK_SECRET_BEST`.
* **Tata Simulator (`tata`):** Tata Neu / Power; distinct secret `WEBHOOK_SECRET_TATA`.

Cross-tenant secret reuse or payload leakage is impossible because tenant verification resolves the exact secret from `{company}` path parameter and validates `payload.fiduciary_slug == company` (`403` on mismatch).

### 3.2 Simulator Internal State Machine (`ACTIVE → PAUSED → DELETED`)

```mermaid
stateDiagram-v2
    [*] --> ACTIVE : Seeded consent active in simulator registry
    ACTIVE --> PAUSED : Verified consent.withdrawal webhook (processing halted)
    PAUSED --> ACTIVE : Verified consent.granted re-activation webhook
    PAUSED --> DELETED : Verified deletion.requested webhook (no legal hold)
    PAUSED --> LEGAL_HOLD_LOCKED : Deletion blocked (statutory basis active)
    ACTIVE --> LEGAL_HOLD_LOCKED : Statutory hold flagged on record
```

### 3.3 Simulator Webhook Processing Pipeline
1. Receive `POST /mock/{company}/webhook/consent`.
2. Verify `X-Webhook-Signature` (`t=<unix>,v1=<hex>`) using tenant secret (`hmac.compare_digest`). Reject `401` if invalid/missing or `|now - t| > 300`.
3. Check `X-Webhook-Id` in short-lived replay table/cache (TTL = 600s). Reject `409 REPLAY_DETECTED` if seen with different idempotency context.
4. Check `Idempotency-Key` in `simulator_idempotency_keys` (unique per `tenant_slug + idempotency_key`). If already processed with identical payload hash, immediately return stored `200` ACK JSON without mutating state again; if different payload hash, return `409 IDEMPOTENCY_CONFLICT`.
5. Validate payload via Pydantic v2; check fault-injection flags (`force_503`, `force_timeout_ms`, `force_bad_ack_sig`, `skip_callback`).
6. Apply tenant transition (`ACTIVE -> PAUSED` on `consent.withdrawal`; `PAUSED -> DELETED` on `deletion.requested` unless `is_legal_hold = true`, in which case return `LEGAL_HOLD_ACTIVE`).
7. Generate `simulator_tx_ref` (e.g., `SIM-REL-20270118-9F2A`), sign ACK payload with tenant secret, persist idempotency record, return `200 OK` synchronous ACK envelope **AND/OR** asynchronously POST signed callback to `Consent Manager /api/webhooks/fiduciary-ack` (configurable sync+async mode; default: immediate signed response + async confirmation event so both synchronous demo and async callback paths are exercised).

---

## 4. Supporting Admin / Auditor Console (`apps/admin-web`)

* **Scope Status:** Explicitly classified as **Supporting / Stretch Scope** (not one of the 4 citizen MVP screens).
* **RBAC Matrix:**

| Capability | `DPO_VIEWER` | `AUDITOR` | `ADMIN` | Citizen (`citizen-web`) |
|---|---|---|---|---|
| View Simulator Health & Latency | Allow | Allow | Allow | Deny |
| View Pseudonymous Audit Events & Webhook Logs | Allow | Allow | Allow | Own records only (`/history`) |
| Verify Hash Chain & Export Compliance Bundle | Allow | Allow | Allow | Own records only |
| Retry `FAILED_DLQ` Webhooks | Deny | Allow | Allow | Deny |
| Toggle Simulator Fault-Injection Flags | Deny | Deny | Allow | Deny |
| Reset / Reseed Demo Data | Deny | Deny | Allow (non-prod only) | Deny |
| Modify Citizen `user_consents` Directly | **Deny (Never)** | **Deny (Never)** | **Deny (Never)** | Own consent via explicit UI |
| View Raw Phone / Aadhaar / PAN / Bank Data | **Deny (Never exists)** | **Deny (Never exists)** | **Deny (Never exists)** | **Deny (Never exists)** |
