# API Contracts — REST Endpoints

**Status:** API design document (pre-implementation). Consistent across citizen app, backend, admin app, simulators.

## Citizen API (via FastAPI backend)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v1/consent/grant` | POST | Grant consent (explicit, unbundled) |
| `/api/v1/consent/withdraw` | POST | Withdraw consent (one-tap) |
| `/api/v1/consent/history` | GET | List consent history |
| `/api/v1/consent/receipt/{id}` | GET | Download consent receipt (JSON/PDF) |
| `/api/v1/consent/data-footprint` | GET | My Data Footprint summary |
| `/api/v1/analyze/privacy-notice` | POST | Upload notice/screenshot for Gemini analysis |
| `/api/v1/health` | GET | Health check |

## Admin API (separate namespace, RBAC-protected)

| Endpoint | Method | Purpose | Role |
|----------|--------|---------|------|
| `/api/v1/admin/fiduciaries` | GET/POST | Manage fiduciary simulators | Admin |
| `/api/v1/admin/audit-events` | GET | View audit events | Admin/Auditor |
| `/api/v1/admin/audit-events/export` | GET | Export audit (JSON/PDF) | Admin/Auditor |
| `/api/v1/admin/consents` | GET | View all consents | Admin |
| `/api/v1/admin/withdrawals` | GET | Process withdrawal requests | Admin |

## Fiduciary Webhook API (simulator callbacks)

| Endpoint | Method | Purpose | Security |
|----------|--------|---------|----------|
| `/webhooks/consent-received` | POST | Fiduciary acknowledges consent | HMAC-SHA256 |
| `/webhooks/withdrawal-received` | POST | Fiduciary acknowledges withdrawal | HMAC-SHA256 |
| `/webhooks/withdrawal-acknowledged` | POST | Fiduciary confirms withdrawal | HMAC-SHA256 |
| `/webhooks/processing-stopped` | POST | Fiduciary confirms processing stopped | HMAC-SHA256 |

## Contract Consistency
- All endpoints typed: TypeScript (frontend) + Pydantic v2 (backend)
- OpenAPI/Swagger docs at `/docs`
- Shared types in `packages/shared-types/`
- Citizen and admin APIs use separate namespaces
