# System Context — AETHER '27 DPDP Consent Manager

**Owner:** `aether-architect`
**Date:** 31 December 2026
**Status:** Phase 2 Specification

---

## 1. System Context Overview

AETHER '27 operates as an independent, **data-blind privacy control intermediary** sitting between Indian citizens (**Data Principals**) and simulated enterprise organizations (**Data Fiduciaries**). It exchanges **consent metadata, notice snapshots, and cryptographically signed status signals**—never raw underlying personal data (Aadhaar, PAN, bank details, billing records, or GPS traces).

```mermaid
flowchart LR
    Citizen["Indian Citizen (Data Principal)\nEN / HI / MR Browser"]
    Admin["DPO / Auditor Operator\n(Supporting RBAC Console)"]

    subgraph AetherPlatform["AETHER '27 Platform Boundary"]
        CitizenWeb["Citizen Web App\n(apps/citizen-web - Next.js)"]
        AdminWeb["Admin & Auditor App\n(apps/admin-web - Next.js)"]
        CoreAPI["Consent Manager API & Outbox\n(services/api - FastAPI + Redis 7)"]
        PG[("PostgreSQL 16\nConsent Core, Anchored Audit & Sim")]
    end

    subgraph ExternalAndSim["External AI & Simulated Fiduciaries"]
        Gemini["Google Gemini API\n(Multimodal Screening Only)"]
        SimService["Fiduciary Simulator Service\n(services/fiduciary-simulator)"]
        Reliance["Reliance Simulator\n(Jio / Retail)"]
        BEST["BEST Simulator\n(Transit / Power)"]
        Tata["Tata Simulator\n(Neu / Power)"]
    end

    Citizen -->|"HTTPS (JWT Cookie)"| CitizenWeb
    Admin -->|"HTTPS (Admin RBAC JWT)"| AdminWeb
    CitizenWeb -->|"REST /api/*"| CoreAPI
    AdminWeb -->|"REST /api/admin/*"| CoreAPI
    CoreAPI -->|"ACID Tx / Append-Only Audit"| PG
    CoreAPI -->|"Fail-Closed PII-Scrubbed Transient Bytes"| Gemini
    CoreAPI -->|"Signed Outbound Webhook (kid HMAC)"| SimService
    SimService -->|"Signed Inbound ACK (Distinct kid)"| CoreAPI
    SimService --> Reliance
    SimService --> BEST
    SimService --> Tata
```

---

## 2. Actors, External Systems & Trust Boundaries

| Actor / System | Trust Level | Responsibility | What Crosses the Boundary | What MUST NEVER Cross |
|---|---|---|---|---|
| **Citizen Browser** | Untrusted Client | Render 4 MVP screens; capture consent instructions; upload notices | Session JWT cookie (`HttpOnly`), pseudonymous `user_id`, purpose selections, uploaded notice files | `GEMINI_API_KEY`, webhook HMAC secrets, DB credentials, raw Aadhaar/PAN/phone stored client-side |
| **Admin / Auditor Browser** | Privileged Internal Client (RBAC) | View simulator telemetry, DLQ failures, verify hash chains, reset demo data | Admin RBAC JWT, pseudonymous event IDs, aggregate counts | Raw citizen PII, ability to mutate citizen consent states |
| **Consent Manager Backend (`services/api`)** | High-Trust Core | Enforce auth/IDOR checks, consent state machine, outbox dispatch, hash-chained audit, AI PII scrubbing | Signed webhooks, Ed25519 receipts, redacted notice buffers | Persistence of raw PII, trusting client-supplied `user_id` without JWT check |
| **Google Gemini API** | External Third-Party SaaS | Extract clauses, dark patterns, and multilingual plain-language summaries | Transient PII-redacted notice text/image bytes, strict JSON schema | Raw Aadhaar/PAN/phone/bank values, unredacted customer records, direct DB access |
| **Fiduciary Simulator Service** | Simulated External Partner Trust Zone | Verify Consent Manager directional `kid` HMAC webhooks, track virtual processing (`ACTIVE -> PAUSED -> DELETED`), send distinct inbound `kid` ACKs | `pairwise_subject_id`, `purpose_code`, `processing_basis`, `consent_id`, `key_id` (`kid`), HMAC headers | Direct DB access to Consent Manager `public.*` schema, raw `users.id`, real enterprise credentials |

---

## 3. Explicit Trust Boundaries

1. **Boundary TB-1 (Browser ↔ Backend API):** All inputs validated via Pydantic v2; citizen `{user_id}` paths checked against signed `HttpOnly` JWT `sub` claim; zero secrets in Next.js bundles (`no-secrets-frontend`).
2. **Boundary TB-2 (Citizen App ↔ Admin App):** Physically separate Next.js codebases, builds, ports, auth realms, and `/api/` vs `/api/admin/` route prefixes (`separate-apps`).
3. **Boundary TB-3 (Consent Manager ↔ Fiduciary Simulators):** Zero shared runtime credentials or cross-schema access; all HTTP webhooks use separate per-fiduciary outbound vs inbound `kid` HMAC-SHA-256 keys, ±5 minute timestamps, unique `X-Webhook-Id` nonces, `Idempotency-Key` headers, and immediate revocation checks (`401 KEY_REVOKED`).
4. **Boundary TB-4 (Consent Manager ↔ Gemini API):** Fails closed if local PII/OCR scrubbing fails (`503 AI_PRIVACY_GUARD_UNAVAILABLE`) or provider DPA/ZDR requirements are unmet (`503 AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET` in free/unverified tiers); files remain strictly in RAM; Gemini output is parsed against a strict Pydantic/JSON schema and never executes state transitions (`validate-ai-code`).
5. **Boundary TB-5 (Simulated vs Real World & Independent Anchoring):** Explicitly marked at every UI boundary, export header, and API metadata field (`is_simulated: true`), with 7-year Rule 4 audit chains independently checkpointed in `audit_hash_roots`.
