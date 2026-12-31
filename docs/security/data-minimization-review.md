# Data Minimization Review

**Status:** Read-only security review template.

## Data Elements Reviewed

| Data Element | Stored? | Justification | Protection |
|--------------|---------|---------------|------------|
| Consent ID (UUID) | Yes | Required for consent tracking | Internal identifier only |
| Purpose/Scope | Yes | Required for consent specificity | No PII |
| Timestamp | Yes | Required for audit | No PII |
| DataPrincipal internal_reference | Yes | Required for linking | No raw identity docs |
| Aadhaar number | No | — | Never stored |
| PAN number | No | — | Never stored |
| Bank account | No | — | Never stored |
| Phone number (raw) | No | — | Never stored as identifier |
| Phone hash (unsalted) | No | — | Not used as anonymization |

## Reviewer
`privacy-security-reviewer` (read-only)
