# Regulatory Implementation Notes

**Status:** Regulatory research notes for the Aether'27 hackathon prototype.
**Mapping DPDP requirements to technical implementation.**

## Mapping Table

| DPDP Requirement | Technical Implementation | Blueprint Reference |
|-----------------|-------------------------|---------------------|
| Consent must be free, specific, informed, unconditional, unambiguous | Explicit, unbundled consent capture; no pre-ticked boxes | Four citizen screens |
| Right to withdraw consent | One-tap withdrawal button | Consent lifecycle |
| Withdrawal ≠ instant deletion | Separate withdrawal and deletion flows | Consent lifecycle state machine |
| Legal retention separate from consent processing | Retention flag; separate deletion request | Five DB tables |
| Data minimization | No raw Aadhaar/PAN/bank data; UUID internal IDs | Data-blind architecture |
| Notice with consent | Privacy notice scanner (Gemini) | AI document intelligence |
| Audit trail | Tamper-evident audit events | AuditEvent table |
| Consent Manager registration (₹2 crore net worth) | NOT applicable — prototype is not registered | Regulatory research |
| Simulated fiduciaries | Reliance/BEST/Tata webhook simulators | Fiduciary simulator |

## What This Prototype Does NOT Claim
1. Not a registered Consent Manager (no MeitY/DPB registration)
2. No real integration with Reliance, BEST, or Tata (simulators only)
3. Not compliant with the full DPDP Act (main provisions commence May 13, 2027)
4. No verified real-world deletion (simulated only)
5. Does not meet ₹2 crore net worth requirement

## Implementation Priorities for Antigravity
1. Build architecture per blueprint (aether-architect)
2. Implement consent lifecycle with withdrawal ≠ deletion (consent-lifecycle-engineering skill)
3. Implement data-blind storage (data-blind-architecture skill)
4. Implement signed webhooks for fiduciary simulators (signed-webhook-engineering skill)
5. Implement Gemini privacy notice scanner with data minimization (gemini-privacy-notice-analysis skill)
6. Add tests for consent lifecycle and webhook security (qa-engineer)
7. Privacy/security review before any demo (privacy-security-reviewer)
