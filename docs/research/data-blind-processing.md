# Data-Blind Processing — DPDP Requirements

**Status:** Regulatory research notes for the Aether'27 hackathon prototype.

## Data Minimization (DPDP Act)
Personal data must be processed only for the purpose for which consent was given, and only to the extent necessary. Data should not be retained longer than necessary.

## Data-Blind Architecture Principles

1. **Never persist raw Aadhaar, PAN, or bank account data.** These are high-sensitivity identifiers that must not be stored in any database table, log, or cache.
2. **Do not treat unsalted/ordinary hashes of low-entropy identifiers (phone, Aadhaar, PAN) as anonymization.** Low-entropy values are trivially reversible.
3. **Use random internal identifiers (UUIDs) or properly protected keyed identifiers** instead of raw identity values.
4. **Minimize data sent to external AI services.** Redact PII before sending documents to Gemini.
5. **Keep all secrets in environment variables.**
6. **Restrict administrative access** via RBAC (least privilege).
7. **Maintain tamper-evident audit events** for every data access or consent change.

## Implementation Mapping

| Regulatory Concept | Technical Implementation |
|-------------------|-------------------------|
| Purpose limitation | Consent record with specific purpose and scope |
| Data minimization | Store only consent ID, purpose, scope, timestamp, internal UUID |
| Storage limitation | Retention schedule; deletion after purpose fulfilled (subject to legal retention) |
| Security safeguards | HMAC-signed webhooks, RBAC, audit trails, encryption at rest/transit |

## References
- DPDP Act, 2023 — Sections on purpose limitation, data minimization, security
- DPDP Rules, 2025 — Security safeguards and notice requirements
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
