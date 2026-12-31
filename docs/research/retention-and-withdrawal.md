# Consent Withdrawal and Legal Retention — DPDP Requirements

**Status:** Regulatory research notes for the Aether'27 hackathon prototype.

## Consent Withdrawal

Under the DPDP Act, a data principal has the right to withdraw consent at any time.

### Key Principles
1. **Withdrawal must be as easy as granting consent.** (One-tap withdrawal in this prototype.)
2. **Withdrawal stops processing.** Once consent is withdrawn, the data fiduciary must stop processing personal data for that purpose.
3. **Withdrawal does not affect lawfulness of processing before withdrawal.** Processing that occurred while consent was valid remains lawful.
4. **Withdrawal ≠ instant deletion.** Deletion is a separate request, subject to legal retention requirements.

## Legal Retention

1. **Legal retention and consent-based processing are separate.** Retention may continue after withdrawal if required by law.
2. **Seven-year record retention** (to verify against DPDP Rules, 2025) — consent records and audit events may need to be retained for up to seven years.
3. **Retention exceptions** exist for legal proceedings, regulatory requirements, etc.

## Implementation Mapping

| State | Meaning | Transition |
|-------|---------|------------|
| consent_granted | Data principal gave consent | Explicit consent capture |
| withdrawal_requested | Data principal requested withdrawal | One-tap withdrawal |
| withdrawal_acknowledged | Fiduciary acknowledged withdrawal | Signed webhook acknowledgement |
| processing_stopped | Processing ceased | Backend halts processing |
| deletion_requested | Data principal requested deletion | Separate request |
| legal_retention | Data retained for legal reasons | Legal retention schedule applies |

## Critical Distinctions
- Consent withdrawal → processing stopped (NOT instant deletion)
- Deletion request → separate from withdrawal, subject to legal retention
- Legal retention → may continue after withdrawal for legal obligations

## References
- DPDP Act, 2023 — Right to withdraw consent
- DPDP Rules, 2025 — Record retention (verify seven-year requirement)
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
