# System Architecture — Aether'27 DPDP Consent Manager

**Status:** Architecture design document (pre-implementation). No application code built yet.

## Components

```
┌─────────────────────────────────────────────────────────────────────┐
│                    Citizen-Facing Web App (Next.js)                  │
│              apps/citizen-web/ — React, Tailwind, shadcn/ui          │
│  Screens: My Data Footprint | Consent Mgmt | Consent History |       │
│           AI Privacy Notice Scanner (EN/HI/MR)                       │
└─────────────────────────────────────────────────────────────────────┘
                              │ HTTPS/REST
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                 FastAPI Backend — Consent Engine                     │
│              services/api/ — Python, Pydantic, SQLAlchemy            │
│  Tables: Consent | AuditEvent | DataPrincipal | DataFiduciary |     │
│                    ConsentReceipt (Alembic migrations)               │
└─────────────────────────────────────────────────────────────────────┘
                              │ Signed Webhooks (HMAC-SHA256)
                    ┌─────────┴─────────┐
                    ▼                   ▼
         ┌─────────────────┐  ┌─────────────────┐
         │  Reliance Sim   │  │   BEST Sim      │
         │ (Jio/Retail)    │  │ (Transit/Power) │
         │ services/...    │  │ services/...    │
         └─────────────────┘  └─────────────────┘
                    ┌─────────────────┐
                    ▼
         ┌─────────────────┐
         │   Tata Sim      │
         │ (Neu/Power)     │
         │ services/...    │
         └─────────────────┘
                              │
                              ▼
                    ┌─────────────────┐
                    │   PostgreSQL    │
                    │   (Alembic)     │
                    └─────────────────┘
                              │
                              ▼
              ┌─────────────────────────┐
              │  Admin Dashboard (Next) │
              │  apps/admin-web/ + RBAC │
              └─────────────────────────┘
                              │
                              ▼
              ┌─────────────────────────┐
              │   Gemini API (multimodal)│
              │ Privacy notice analysis │
              └─────────────────────────┘
```

## Data Flow
1. Citizen interacts with citizen web app (consent grant/withdrawal/scanner)
2. Citizen app calls FastAPI backend REST API
3. Backend writes to PostgreSQL (5 tables)
4. Backend sends signed webhooks to fiduciary simulators
5. Simulators acknowledge via signed webhooks
6. Admin dashboard reads audit events via separate API
7. Gemini analyzes privacy notices/screenshots (via backend, PII redacted)

## Module Boundaries
- Citizen app: consent UI, scanner UI, multilingual
- Admin app: fiduciary mgmt, audit viewing, RBAC
- Backend API: consent engine, webhook handling, Gemini integration
- Fiduciary simulators: webhook delivery, HMAC signing, acknowledgement
- Shared types: `packages/shared-types/` (TypeScript + Python mirrored)

## Security Boundaries
- No secrets in frontend (all via env vars)
- Gemini API key backend-only
- Webhook signing keys backend-only
- Admin RBAC restricted
- Audit events tamper-evident
