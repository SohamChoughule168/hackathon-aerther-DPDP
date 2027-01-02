# Phase 5C Production Readiness & Prototype Honest Boundary Checklist

**Last Updated:** 2027-01-02

> [!NOTE]
> AETHER '27 is a **hackathon prototype and architectural reference**, NOT a registered DPDP Consent Manager under Rule 4 / First Schedule. Items marked **Implemented & Tested** are verified in code and CI; items marked **External Prerequisite** require operator infrastructure, KMS, or regulatory registration before live public deployment.

| Area | Control / Requirement | Status | Notes / Verification Reference |
|---|---|---|---|
| **Data Blindness** | Zero raw phone/Aadhaar/PAN/bank storage; keyed HMAC identifiers | **Implemented & Tested** | `test_security_rbac_idor.py`, `pii_guard.py`, `assert_manifest_pii_free` |
| **PostgreSQL 16 Schema & Isolation** | `aether_app` vs `sim_app` least-privilege roles; append-only `audit_events`, `consent_notices`, `audit_checkpoint_leaves`; pool limits & `statement_timeout` | **Implemented & Tested** | `01_roles_and_schemas.sh`, Migrations `0001`–`0004`, CI `postgres-redis-ocr-integration` |
| **Redis 7 Security Controls** | Fail-closed when `REDIS_MEMORY_FALLBACK=false`; JTI denylist, replay nonces, rate limiting, AOF volume | **Implemented & Tested** | `test_redis_and_ocr_runtime.py`, `test_phase5c_resilience.py` |
| **Transactional Outbox & Crash Recovery** | `SKIP LOCKED` claims, split timeouts, per-fiduciary circuits/bulkheads, stale `DISPATCHED` lease recovery, per-attempt nonces, DLQ + audited retry | **Implemented & Tested** | `test_phase5c_resilience.py`, `test_webhook_crypto_faults.py`, CI outage injection |
| **Audit Chain & Standalone Verifier** | Per-user SHA-256 chain + global domain-separated Merkle checkpoints + zero-ORM `verify_audit_anchor.py` | **Implemented & Tested** | `test_external_anchoring.py`, `test_phase5c_resilience.py` |
| **PG Backup & Restore Drill** | `pg_dump` + isolated scratch restore preserving counts, append-only triggers, & manifest verification | **Implemented & Tested** | `scripts/verify_pg_backup_restore.py` executed in CI `postgres-redis-ocr-integration` |
| **AI Privacy Gate & Outage Isolation** | Fail-closed OCR PII masking (`eng+hin+mar`), `ProviderPolicyGate`, Terms check, concurrency cap, circuit breaker | **Implemented & Tested** | `test_ai_scanner_privacy.py`, `test_phase5c_resilience.py` |
| **Frontend & WCAG Accessibility** | Citizen Screen 1–4 (EN/HI/MR), Admin resilience panel, TypeScript strict + Playwright + `axe-core` AA | **Implemented & Tested** | `citizen.e2e.spec.ts`, CI `frontend` + `docker-compose-e2e` |
| **External Live GCS WORM Bucket** | Real retention-locked GCS bucket + Workload Identity / ADC verification | **External Prerequisite (Pending)** | Adapter tested via mocks; dry-run config check works; requires operator bucket (`PHASE_5B1_LIVE_VERIFICATION.md`) |
| **Live External Gemini API Calls** | Adult-gated / Vertex AI CMA+CDPA+ZDR commercial approval & live API key | **External Prerequisite (Disabled)** | Intentionally disabled (`AI_PROVIDER=synthetic`, `GEMINI_CITIZEN_WORKFLOW_APPROVED=false`) |
| **HSM / Cloud KMS Manifest Signing** | Hardware-backed Ed25519 / KMS signer replacing `ENV_MANAGED_ED25519` software key | **External Prerequisite (Future)** | Explicit software trust disclosure in manifest/admin UI |
| **Legal Registration & Real Fiduciary APIs** | DPDP Board registration (`First Schedule` net worth & audit), real Reliance/BEST/Tata APIs | **Out of Prototype Scope** | Simulators only; explicitly disclosed in UI, APIs, & docs |
