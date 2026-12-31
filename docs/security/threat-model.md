# Threat Model — STRIDE

**Status:** Read-only threat modeling document.

## STRIDE Analysis

| Threat | Asset | Impact | Mitigation | Status |
|--------|-------|--------|------------|--------|
| Spoofing | Webhook endpoints | Unauthorized state changes | HMAC-SHA256 verification | Pending |
| Tampering | Audit events | False audit trail | Tamper-evident (hash chain/signed) | Pending |
| Repudiation | Consent actions | Denied consent/withdrawal | Signed acknowledgements, audit log | Pending |
| Information disclosure | PII data | Privacy breach | Data minimization, no raw PII stored | Pending |
| Denial of service | API endpoints | Service disruption | Rate limiting, retry with backoff | Pending |
| Elevation of privilege | Admin functions | Unauthorized admin access | RBAC, least privilege | Pending |

## Assets
- Consent records
- Audit events
- Data principal identifiers (internal only)
- Webhook signing keys
- Gemini API key

## Reviewer
`privacy-security-reviewer` (read-only)
