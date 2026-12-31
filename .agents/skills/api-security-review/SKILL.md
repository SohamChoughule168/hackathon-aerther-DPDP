---
name: api-security-review
description: API security review procedures adapted from OWASP Secure Agent Playbook. Covers REST API security, input validation, authentication, authorization, rate limiting, and webhook security. Use when reviewing FastAPI backend endpoints, consent APIs, or fiduciary webhook APIs.
---

# API Security Review

## Source Attribution

Procedures adapted from **OWASP Secure Agent Playbook** (https://github.com/OWASP/secure-agent-playbook), specifically the AI Security Verification Standard (AISVS) and agent security audit plays. Original OWASP attribution and licence preserved. No OWASP code or datasets copied — only documented procedures referenced.

## When to activate

Use this skill when:
- Reviewing FastAPI backend API endpoints for security defects
- Auditing consent management API contracts (grant, withdraw, history, receipt)
- Reviewing fiduciary webhook API security (HMAC signing, timestamp validation, replay protection)
- Evaluating API input validation, authentication, and authorization
- Performing pre-deployment API security assessment

## Review checklist

### 1. Input validation (Pydantic v2)
- [ ] All request bodies validated with Pydantic v2 models
- [ ] No `any` types in request/response schemas
- [ ] Input length limits enforced
- [ ] Schema validation on all structured inputs
- [ ] Type coercion vulnerabilities checked

### 2. Authentication and authorization
- [ ] All sensitive endpoints require authentication
- [ ] RBAC enforced (least privilege)
- [ ] Admin endpoints separated from citizen endpoints
- [ ] Session management secure
- [ ] Privilege escalation prevented

### 3. API security controls
- [ ] Rate limiting on all endpoints
- [ ] Error handling does not leak internal paths or stack traces
- [ ] No verbose error logging to client-facing responses
- [ ] CORS properly configured
- [ ] Content Security Policy headers set

### 4. Webhook security (signed webhooks)
- [ ] HMAC-SHA256 signature verification on all webhook payloads
- [ ] Timestamp validation (±5 minute tolerance)
- [ ] Nonce/replay protection (webhook-id cache)
- [ ] Idempotency key deduplication
- [ ] Acknowledgement verification for withdrawals

### 5. Consent API specific
- [ ] Consent grant requires explicit, unbundled consent
- [ ] Withdrawal as easy as granting (one-tap)
- [ ] Withdrawal ≠ instant deletion (separate flows)
- [ ] Audit event created on every state transition
- [ ] No raw PII (Aadhaar/PAN/bank) in API requests/responses

## Output format

```
## API Security Review: [Endpoint/Component]

### Endpoints Reviewed
| Endpoint | Method | Auth Required | Validation | Issues |

### Findings
[Standard finding template per issue]

### Recommendations
[Prioritized list]
```

## References

- OWASP Secure Agent Playbook: https://github.com/OWASP/secure-agent-playbook
- OWASP API Security Top 10
- OWASP ASVS
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
