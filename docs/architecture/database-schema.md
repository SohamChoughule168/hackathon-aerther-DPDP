# Database Schema — Five Tables (Blueprint-Preserved)

**Status:** Schema design document (pre-implementation). Matches the blueprint exactly.

## The Five Tables

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `Consent` | Consent grants and withdrawals | id (UUID), data_principal_id, purpose, scope, state, timestamp, legal_basis |
| `AuditEvent` | Tamper-evident audit log | id (UUID), event_type, actor, timestamp, consent_id, before_state, after_state, signature |
| `DataPrincipal` | Citizen identity (internal ref only) | id (UUID), internal_reference, created_at (NO raw Aadhaar/PAN/bank) |
| `DataFiduciary` | Fiduciary registry (simulators) | id (UUID), name, sector, webhook_url, signing_key_ref, is_simulator |
| `ConsentReceipt` | Receipts issued to citizens | id (UUID), consent_id, receipt_reference, issued_at, format |

## Data-Blind Constraints
- NO raw Aadhaar, PAN, or bank data in any table
- NO unsalted phone hashes as identifiers
- Use UUIDs for all primary keys and references
- DataPrincipal stores only internal_reference, not identity documents

## Alembic Migrations
- Initial migration creates all 5 tables
- Future migrations versioned under `services/api/alembic/versions/`
- No data-destroying migrations in prototype phase

## Relationships
- Consent → DataPrincipal (many-to-1)
- Consent → DataFiduciary (many-to-1)
- AuditEvent → Consent (many-to-1)
- ConsentReceipt → Consent (1-to-1)
