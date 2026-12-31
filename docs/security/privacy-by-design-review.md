# Privacy-by-Design Review

**Status:** Read-only security/privacy review template (to be completed by `privacy-security-reviewer`).

## Review Checklist

| Item | Requirement | Status |
|------|-------------|--------|
| No raw Aadhaar/PAN/bank data persisted | Data-blind architecture | Pending |
| No unsalted phone hashes as anonymization | Data-blind architecture | Pending |
| Random internal identifiers (UUIDs) | Data-blind architecture | Pending |
| Minimize data to Gemini | AI data minimization | Pending |
| Secrets in env vars only | No secrets frontend | Pending |
| Admin RBAC restricted | RBAC model | Pending |
| Tamper-evident audit events | Consent lifecycle | Pending |
| Separate citizen/admin apps | Separate apps rule | Pending |
| Withdrawal ≠ deletion | Retention separation | Pending |
| Legal retention separate | Retention separation | Pending |

## Reviewer
`privacy-security-reviewer` (read-only — cannot modify files)

## References
- `data-blind-architecture` skill
- DPDP Act, 2023; DPDP Rules, 2025
