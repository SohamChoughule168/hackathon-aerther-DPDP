# OWASP Top 10 Security Review

**Status:** Read-only security review template.

## OWASP Top 10 (2021) — Application to Aether'27

| OWASP Category | Relevance | Mitigation | Status |
|----------------|-----------|------------|--------|
| A01: Broken Access Control | Admin RBAC | Role-based access, least privilege | Pending |
| A02: Cryptographic Failures | Webhook signing, data at rest | HMAC-SHA256, TLS, env var keys | Pending |
| A03: Injection | API inputs | Pydantic v2 validation, parameterized queries | Pending |
| A04: Insecure Design | Privacy-by-design | Data minimization, no raw PII | Pending |
| A05: Security Misconfiguration | Docker, env vars | .env.example templates, no hardcoded secrets | Pending |
| A06: Vulnerable Components | Dependencies | Regular updates, lockfiles | Pending |
| A07: Identification/Auth Failures | User auth | Secure session management | Pending |
| A08: Software/Data Failures | Logging | No PII in logs, tamper-evident audit | Pending |
| A09: SSRF | Webhook callbacks | Validate webhook URLs, allowlist fiduciaries | Pending |
| A10: Insufficient Logging | Audit trail | Tamper-evident audit events | Pending |

## Reviewer
`privacy-security-reviewer` (read-only)
