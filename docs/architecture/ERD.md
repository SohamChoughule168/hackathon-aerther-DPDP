# Entity-Relationship Diagram & Database Architecture — AETHER '27

**Owner:** `aether-architect` & `backend-engineer`
**Date:** 31 December 2026
**Target Engine:** PostgreSQL 16 (via SQLAlchemy 2.0 Async + Alembic)

---

## 1. Blueprint Core Tables vs. Phase 2 Extension Tables (ADR-001)

This schema **preserves all five core tables and every initial blueprint field** (`users`, `fiduciaries`, `consent_purposes`, `user_consents`, `audit_events`) while elevating them to production quality (UUIDv4 PKs, explicit FKs, uniqueness, composite/partial indexes, PostgreSQL ENUMs/CHECKs, optimistic `version`, correlation/idempotency keys, hash chaining, and retention metadata).

Seven **Phase 2/2.1 Extension Tables** (`consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`, `audit_hash_roots`, `webhook_key_states`, `consent_notices`) support cryptographic receipts, transactional webhook retries, AI scan drafts, Admin RBAC, independent audit hash-root anchoring, directional webhook key lifecycle, and 7-year retrievable versioned notice records without bloating or replacing the 5-table core. An isolated **`simulator`** PostgreSQL schema houses the fiduciary simulator tables (`simulator_processing_records`, `simulator_webhook_nonces`) under a separate DB role (`sim_app`).

---

## 2. Entity-Relationship Diagram (Mermaid)

```mermaid
erDiagram
    users ||--o{ user_consents : "owns consents"
    users ||--o{ audit_events : "has audit trail"
    users ||--o{ consent_receipts : "receives receipts"
    users ||--o{ notice_analyses : "runs AI scans"
    users ||--o{ audit_hash_roots : "anchored checkpoints"

    fiduciaries ||--o{ consent_purposes : "defines purposes"
    fiduciaries ||--o{ consent_notices : "issues versioned notices"
    fiduciaries ||--o{ audit_events : "referenced in"
    fiduciaries ||--o{ webhook_deliveries : "target of outbox"
    fiduciaries ||--o{ webhook_key_states : "owns directional keys"

    consent_purposes ||--o{ consent_notices : "versioned notice for"
    consent_purposes ||--o{ user_consents : "governs"

    consent_notices ||--o{ user_consents : "accompanies"
    consent_notices ||--o{ audit_events : "7-yr retrievable notice"

    user_consents ||--o{ audit_events : "transitions logged"
    user_consents ||--o{ consent_receipts : "evidenced by"

    audit_events ||--o| webhook_deliveries : "dispatched via outbox"
    audit_events ||--o| consent_receipts : "anchored in receipt"

    users {
        uuid id PK
        varchar phone_hash UK
        smallint phone_hash_key_version
        varchar preferred_lang
        varchar display_alias
        boolean is_demo_user
        timestamptz created_at
        timestamptz updated_at
    }

    fiduciaries {
        uuid id PK
        varchar slug UK
        varchar name
        varchar category
        varchar webhook_url
        varchar outbound_signing_key_ref
        varchar inbound_signing_key_ref
        varchar active_outbound_kid
        varchar active_inbound_kid
        integer dpdp_score
        boolean is_simulator
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }

    consent_purposes {
        uuid id PK
        uuid fiduciary_id FK
        varchar purpose_code
        varchar data_type
        varchar processing_basis
        varchar legitimate_use_subground
        varchar service_criticality
        varchar retention_constraint
        jsonb localized_content
        boolean is_mandatory
        varchar legal_hold_reason
        varchar legal_hold_basis
        integer legal_hold_duration_days
        varchar risk_severity
        varchar risk_reason_code
        boolean is_active
        integer version
        timestamptz created_at
        timestamptz updated_at
    }

    consent_notices {
        uuid id PK
        uuid fiduciary_id FK
        uuid purpose_id FK
        varchar notice_version
        varchar lang
        text title
        text full_notice_text
        jsonb notice_payload_json
        varchar notice_sha256 UK
        timestamptz retention_until
        timestamptz created_at
    }

    user_consents {
        uuid id PK
        uuid user_id FK
        uuid purpose_id FK
        uuid notice_version_id FK
        varchar processing_basis
        varchar legitimate_use_subground
        varchar service_criticality
        varchar retention_constraint
        varchar status
        varchar processing_status
        varchar deletion_status
        varchar retention_status
        text notice_snapshot
        varchar notice_snapshot_hash
        varchar notice_lang
        timestamptz legal_hold_expires_at
        timestamptz retention_until
        integer version
        timestamptz granted_at
        timestamptz withdrawn_at
        timestamptz updated_at
        timestamptz created_at
    }

    audit_events {
        uuid id PK
        bigint user_chain_seq
        uuid user_id FK
        uuid fiduciary_id FK
        uuid user_consent_id FK
        uuid transferee_fiduciary_id FK
        uuid notice_version_id FK
        uuid correlation_id
        varchar idempotency_key UK
        varchar action
        varchar processing_basis
        varchar legitimate_use_subground
        varchar service_criticality
        varchar retention_constraint
        varchar reason_code
        varchar notice_snapshot_hash
        varchar notice_lang
        jsonb sharing_metadata
        jsonb before_state
        jsonb after_state
        varchar webhook_status
        varchar simulator_tx_ref
        varchar prev_event_hash
        varchar event_hash UK
        uuid anchor_root_id FK
        timestamptz retention_until
        timestamptz created_at
    }

    consent_receipts {
        uuid id PK
        uuid user_id FK
        uuid user_consent_id FK
        uuid audit_event_id FK
        varchar receipt_ref UK
        varchar payload_hash
        text ed25519_signature
        varchar key_id
        jsonb receipt_payload
        timestamptz retention_until
        timestamptz issued_at
    }

    webhook_deliveries {
        uuid id PK
        uuid audit_event_id FK
        uuid fiduciary_id FK
        uuid webhook_id UK
        varchar idempotency_key UK
        varchar event_type
        jsonb payload
        varchar status
        integer attempt_count
        integer max_attempts
        integer last_http_status
        varchar last_error_code
        varchar simulator_tx_ref
        timestamptz next_attempt_at
        timestamptz acknowledged_at
        timestamptz created_at
        timestamptz updated_at
    }

    notice_analyses {
        uuid id PK
        uuid user_id FK
        varchar input_type
        varchar source_lang
        varchar output_lang
        varchar input_sha256
        boolean pii_redacted
        integer redacted_entity_count
        numeric overall_risk_score
        boolean requires_human_review
        varchar review_status
        jsonb findings_json
        varchar model_id
        timestamptz expires_at
        timestamptz created_at
    }

    admin_operators {
        uuid id PK
        varchar username UK
        varchar password_hash
        varchar role
        boolean is_active
        timestamptz last_login_at
        timestamptz created_at
    }

    audit_hash_roots {
        uuid id PK
        varchar anchor_scope
        uuid user_id FK
        bigint max_user_chain_seq
        varchar merkle_or_chain_root UK
        integer event_count
        text ed25519_anchor_signature
        varchar key_id
        varchar external_anchor_ref
        timestamptz retention_until
        timestamptz anchored_at
    }

    webhook_key_states {
        varchar kid PK
        uuid fiduciary_id FK
        varchar direction
        varchar secret_env_ref
        varchar status
        varchar revocation_reason
        timestamptz activated_at
        timestamptz rotated_at
        timestamptz revoked_at
    }
```

---

## 3. Relationship & Foreign Key Rules

| Relationship | Cardinality | FK Column | On Delete Behavior | Rationale |
|---|---|---|---|---|
| `users` → `user_consents` | 1 : N | `user_consents.user_id` | `RESTRICT` | Cannot hard-delete user while active consent/retention records exist |
| `fiduciaries` → `consent_purposes` | 1 : N | `consent_purposes.fiduciary_id` | `RESTRICT` | Preserves historical purpose definitions referenced by consents |
| `consent_purposes` → `user_consents` | 1 : N | `user_consents.purpose_id` | `RESTRICT` | Unique composite `(user_id, purpose_id)` ensures 1 active state row per citizen-purpose pair |
| `users` → `audit_events` | 1 : N | `audit_events.user_id` | `RESTRICT` | **DPDP Rule 4 First Sch Part B Item 4(c):** 7-year immutable audit log protection |
| `fiduciaries` → `audit_events` | 1 : N | `audit_events.fiduciary_id` | `RESTRICT` | Audit events cannot become orphaned |
| `user_consents` → `audit_events` | 1 : N | `audit_events.user_consent_id` | `RESTRICT` | Links every state transition to exact consent record |
| `audit_events` → `webhook_deliveries` | 1 : 0..1 | `webhook_deliveries.audit_event_id` | `RESTRICT` | Transactional outbox record linked to triggering audit event |
| `audit_events` → `consent_receipts` | 1 : 0..1 | `consent_receipts.audit_event_id` | `RESTRICT` | Tamper-evident receipt binds to exact immutable audit event |
| `users` → `notice_analyses` | 1 : N | `notice_analyses.user_id` | `CASCADE` | Advisory draft scan results (no raw files/PII); purgeable on user expiry |
| `users` → `audit_hash_roots` | 1 : N | `audit_hash_roots.user_id` | `RESTRICT` | Independent signed root checkpoints protecting 7-year hash chain |
| `fiduciaries` → `webhook_key_states` | 1 : N | `webhook_key_states.fiduciary_id` | `RESTRICT` | Directional (`OUTBOUND`/`INBOUND`) `kid` key lifecycle & revocation state |
| `consent_purposes` → `consent_notices` | 1 : N | `consent_notices.purpose_id` | `RESTRICT` | Immutable 7-year versioned notice records retrieved via `notice_version_id` |

---

## 4. Isolated Simulator Schema (`schema: simulator`)

To enforce strict boundary isolation (`modular-architecture` + TB-3), `services/fiduciary-simulator` reads/writes ONLY inside PostgreSQL schema `simulator` using DB role `sim_app`:
1. `simulator.simulator_processing_records`: `(id UUID PK, tenant_slug VARCHAR, pairwise_subject_id VARCHAR, purpose_code VARCHAR, consent_id UUID, state VARCHAR CHECK (state IN ('ACTIVE','PAUSED','DELETED','LEGAL_HOLD_LOCKED')), is_legal_hold BOOLEAN, last_tx_ref VARCHAR, updated_at TIMESTAMPTZ)` — unique `(tenant_slug, pairwise_subject_id, purpose_code)`.
2. `simulator.simulator_idempotency_keys`: `(id UUID PK, tenant_slug VARCHAR, idempotency_key VARCHAR, payload_hash VARCHAR, response_status INTEGER, response_body JSONB, created_at TIMESTAMPTZ)` — unique `(tenant_slug, idempotency_key)`.
3. `simulator.simulator_nonces`: `(webhook_id UUID PK, tenant_slug VARCHAR, expires_at TIMESTAMPTZ)` — indexed on `expires_at` for replay protection.
4. `simulator.simulator_fault_configs`: `(tenant_slug VARCHAR PK, force_503 BOOLEAN, artificial_delay_ms INTEGER, force_bad_ack_sig BOOLEAN, skip_async_callback BOOLEAN, updated_at TIMESTAMPTZ)`.

---

## 5. Indexing, Partitioning & Alembic Migration Strategy

### Key Indexes
* `users`: Unique index on `(phone_hash, phone_hash_key_version)`.
* `consent_purposes`: Unique `(fiduciary_id, purpose_code)`; index on `(fiduciary_id, risk_severity)`.
* `user_consents`: Unique `(user_id, purpose_id)`; composite index `(user_id, status, processing_status)` for sub-50ms Screen 1 dashboard queries.
* `audit_events`: **Per-user unique `(user_id, user_chain_seq)`** (locked via `SELECT id FROM users WHERE id = :uid FOR UPDATE` so concurrent citizens never fork or block one another, and single-user exports verify cleanly with zero cross-tenant hash exposure), unique `event_hash`, index `(user_id, created_at DESC)` for Screen 4 pagination, index `(correlation_id)`.
* `webhook_deliveries`: Partial index `WHERE status IN ('PENDING', 'RETRYING')` on `(next_attempt_at)` so outbox polling uses an index-only scan over tiny active sets!
* Ephemeral replay & rate-limit state: Consent Manager inbound `/api/webhooks/fiduciary-ack` replay nonces (`X-Webhook-Id`), `jti` logout denylist, and distributed rate-limit counters reside in **Redis 7** (600s TTL on nonces), while `simulator.simulator_nonces` and `public.notice_analyses` (`+30d`) are pruned by scheduled TTL cleanup tasks.

### Database Role Hardening & Append-Only Audit Enforcement
* Application role `aether_app` has `SELECT, INSERT` ONLY on `audit_events`, `consent_receipts`, `consent_notices`, and `audit_hash_roots` (`REVOKE UPDATE, DELETE ... FROM aether_app;`), plus a PostgreSQL `BEFORE UPDATE OR DELETE` trigger on `audit_events` and `consent_notices` raising an exception to guarantee append-only 7-year integrity even against ORM bugs. Clean demo/CI resets run via an external owner-role CLI script (`scripts/reset_demo_db.py`) outside `aether_app` runtime permissions (ADR-013).
* Alembic migrations live in `services/api/alembic/versions/` in 3 ordered steps:
  1. `0001_create_blueprint_core_tables.py` (5 core tables + constraints + audit trigger).
  2. `0002_create_phase2_extensions.py` (`consent_notices`, `consent_receipts`, `webhook_deliveries`, `notice_analyses`, `admin_operators`, `audit_hash_roots`, `webhook_key_states` + notice FK links & append-only triggers).
  3. `0003_create_simulator_schema.py` (isolated `simulator` schema + tables + role grants).
