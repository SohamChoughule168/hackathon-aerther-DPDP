---
name: data-blind-architecture
description: Data-blind architecture patterns for the DPDP Consent Manager. Use when designing data storage, identifiers, and processing to ensure raw PII (Aadhaar, PAN, bank data) is never persisted and low-entropy identifiers are not treated as anonymized.
---

# Data-Blind Architecture

## When to activate
Use this skill whenever a task involves designing data models, storage, identifier strategies, or data flows that touch personal data. The goal is data-blind processing: the system can manage consent without knowing the underlying identity.

## Core principles

1. **Never persist raw Aadhaar, PAN, or bank account data.** These must never be stored in any database table, log, or cache.
2. **Do not treat unsalted or ordinary hashes of low-entropy identifiers (phone, Aadhaar, PAN) as anonymization.** Low-entropy values are trivially reversible via rainbow tables or brute force.
3. **Prefer random internal identifiers or properly protected keyed identifiers.** Use UUIDs or random tokens as internal references; map to external identities only in a protected, isolated key store if absolutely necessary.
4. **Minimize data sent to external AI services.** Redact PII before sending documents to Gemini. Send only the minimum necessary.
5. **Keep all secrets in environment variables.** Never hardcode API keys, signing keys, or database credentials.
6. **Restrict administrative access.** Admin operations require RBAC; least privilege at all times.
7. **Maintain tamper-evident audit events.** Every data access or consent change creates an immutable audit record.

## Identifier strategy

| Approach | Acceptable? | Notes |
|----------|-------------|-------|
| Raw Aadhaar/PAN stored in DB | ❌ Never | Violates data minimization |
| Unsalted SHA-256(phone) as ID | ❌ Never | Low entropy, reversible |
| Salted hash of phone as ID | ⚠️ Caution | Still weak; prefer random ID |
| Random UUID internal ID | ✅ Recommended | No link to real identity |
| Keyed HMAC identifier | ✅ Acceptable | With protected key, high entropy |
| Tokenized reference (vault) | ✅ Acceptable | Isolated mapping store |

## Data flow rules

- Citizen provides consent → system stores only: consent ID, purpose, scope, timestamp, internal identifier (UUID)
- No raw identity documents stored
- Fiduciary webhooks carry only consent references, not raw PII
- Gemini receives only redacted notice text/screenshots — no Aadhaar/PAN/bank fields
- Audit events record consent IDs and actions, not raw personal data

## Database table implications

The five blueprint tables (Consent, AuditEvent, DataPrincipal, DataFiduciary, ConsentReceipt) must:
- Store only internal identifiers, not raw Aadhaar/PAN/bank data
- Use UUIDs for primary keys and references
- Avoid columns named `aadhaar`, `pan`, `account_number`, `raw_phone`

## Security
- Secrets in `.env` only; never committed.
- Admin RBAC enforced.
- Audit events tamper-evident.

## References
- DPDP Act, 2023 — data minimization, purpose limitation
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
