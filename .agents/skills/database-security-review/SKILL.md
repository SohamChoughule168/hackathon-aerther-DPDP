---
name: database-security-review
description: Database security review procedures for PostgreSQL/SQLAlchemy consent data. Covers data-blind storage, encryption at rest, access control, migration security, and audit trail integrity. Use when reviewing the five-table consent database schema and Alembic migrations.
---

# Database Security Review

## When to activate

Use this skill when:
- Reviewing the five-database-table schema (Consent, AuditEvent, DataPrincipal, DataFiduciary, ConsentReceipt)
- Reviewing Alembic migrations for security
- Evaluating database access control and encryption
- Auditing data-blind architecture compliance (no raw PII)
- Reviewing audit trail integrity and tamper-evidence

## Review checklist

### 1. Data-blind storage (DPDP)
- [ ] No raw Aadhaar, PAN, or bank account data in any table
- [ ] No unsalted phone-number hashes as anonymization
- [ ] Random internal identifiers (UUIDs) used for all primary keys
- [ ] DataPrincipal stores only internal_reference, not identity documents
- [ ] No columns named `aadhaar`, `pan`, `account_number`, `raw_phone`

### 2. Access control
- [ ] Database credentials in environment variables only
- [ ] Least-privilege database user for application
- [ ] Admin access restricted via RBAC
- [ ] No direct database access from frontend
- [ ] Connection pooling configured securely

### 3. Encryption and protection
- [ ] Encryption at rest for PostgreSQL
- [ ] TLS for database connections in transit
- [ ] Secrets managed via environment variables (not hardcoded)
- [ ] Audit signing keys protected

### 4. Audit trail integrity
- [ ] Audit events append-only and tamper-evident
- [ ] Hash chain or signed log for audit events
- [ ] Every consent state transition creates audit event
- [ ] Audit events include before/after state, actor, timestamp
- [ ] Audit log access restricted to compliance/audit roles

### 5. Migration security
- [ ] Alembic migrations versioned and reviewed
- [ ] No data-destroying migrations in prototype phase
- [ ] Migration scripts do not contain secrets
- [ ] Schema changes reviewed before application

## PostgreSQL specific
- [ ] Row-level security considered for multi-tenant separation
- [ ] Prepared statements or parameterized queries (SQLAlchemy ORM)
- [ ] Connection timeouts and pool limits set
- [ ] Logging does not capture query parameters with PII

## Output format

```
## Database Security Review: [Schema/Migration]

### Tables Reviewed
| Table | Sensitive Columns | Data-Blind | Access Control | Issues |

### Findings
[Standard finding template per issue]

### Recommendations
[Prioritized list]
```

## References

- DPDP Act, 2023 — data minimization, purpose limitation
- DPDP Rules, 2025 — security safeguards
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
- OWASP ASVS — database security requirements
