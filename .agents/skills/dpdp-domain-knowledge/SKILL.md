---
name: dpdp-domain-knowledge
description: Indian DPDP Act 2023 and DPDP Rules 2025 domain knowledge for the Aether'27 Consent Manager prototype. Use when researching regulatory requirements, consent manager obligations, data principal rights, or compliance mapping.
---

# DPDP Domain Knowledge

## When to activate
Use this skill whenever a task involves interpreting Indian DPDP regulations, mapping legal requirements to technical design, or verifying compliance claims for the Citizen-First DPDP Consent Manager.

## Regulatory foundation (verify against primary sources)

- **DPDP Act, 2023** — India's personal data protection law. Key provisions: consent basis, data principal rights, data fiduciary obligations, consent manager framework, penalties.
- **DPDP Rules, 2025** — operational rules under the Act. Includes Rule 4 and the First Schedule.
- **Rule 4** — consent manager framework and related obligations. Verified commencement: November 13, 2026 (validate against Gazette).
- **Other key provisions** (rights, fiduciary obligations, penalties): verified commencement May 13, 2027 (validate against Gazette).
- **First Schedule** — provisions relevant to consent managers and fiduciaries.

## Key compliance facts to verify (do not assume)

| Item | Status | Source to verify |
|------|--------|------------------|
| Consent Manager registration conditions | To verify | MeitY / Gazette / DPB |
| ₹2 crore minimum net worth for Consent Managers | To verify | DPDP Rules 2025 |
| Data-blind processing requirements | To verify | DPDP Act / Rules |
| Seven-year record retention | To verify | DPDP Rules 2025 |
| Consent withdrawal requirements | To verify | DPDP Act / Rules |
| Data Fiduciary obligations | To verify | DPDP Act, 2023 |
| Legal retention exceptions | To verify | DPDP Rules 2025 |

## Critical distinctions for this prototype

1. **This is a hackathon prototype, not a registered Consent Manager.** Never claim registration with MeitY or the Data Protection Board.
2. **Simulated organizations only.** Reliance (Jio/Retail), BEST (Transit/Power), Tata (Neu/Power) are fiduciary simulators — never claim real integration.
3. **Consent withdrawal ≠ instant deletion.** Withdrawal stops processing; deletion is a separate request subject to legal retention.
4. **Legal retention and consent-based processing are logically separate.** Retention may continue after withdrawal for legal reasons.
5. **Do not reproduce unsupported legal claims.** All regulatory statements must cite official MeitY, Gazette, or Data Protection Board sources.

## Implementation mapping

| Regulatory concept | Technical implementation |
|-------------------|-------------------------|
| Consent grant | Consent record with purpose, scope, timestamp, data principal ID |
| Consent withdrawal | Withdrawal request record; processing stopped flag |
| Acknowledgement | Webhook acknowledgement from fiduciary |
| Processing stopped | Backend halts processing for withdrawn consents |
| Deletion request | Separate deletion request record |
| Legal retention | Retention flag; data retained per legal schedule |
| Audit event | Immutable append-only audit log entry |

## References
- https://meity.gov.in/ (official MeitY)
- https://egazette.gov.in/ (Gazette of India)
- https://dpb.gov.in/ (Data Protection Board of India)

## Security
- Read-only regulatory research. Do not store legal advice as executable code.
- Never embed regulatory interpretations in frontend code.
