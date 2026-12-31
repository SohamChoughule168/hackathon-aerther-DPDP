---
name: data-minimization
description: Permanent project constraint — maintain strict data minimization. Never persist raw Aadhaar/PAN/bank data; never treat unsalted phone hashes as anonymization.
---

# Rule: Strict Data Minimization

## Constraint
Apply privacy-by-design and data minimization at every layer. The system must be data-blind where possible.

## Requirements
1. **Never persist raw Aadhaar, PAN, or bank account data** in any table, log, or cache.
2. **Never treat unsalted or ordinary hashes of low-entropy identifiers (phone, Aadhaar, PAN) as anonymization.**
3. **Use random internal identifiers (UUIDs) or properly protected keyed identifiers** instead of raw identity values.
4. **Minimize data sent to external AI services** (Gemini). Redact PII before sending.
5. **Store all secrets in environment variables** — never in code or config files.
6. **Restrict administrative access** via RBAC (least privilege).
7. **Maintain tamper-evident audit events** for every data access or consent change.
8. **DataPrincipal table** stores only internal identifiers, not raw identity documents.

## Enforcement
- `data-blind-architecture` skill guides all data modeling.
- `privacy-security-reviewer` performs read-only review of all data designs.
- `backend-engineer` ensures database schema complies.
