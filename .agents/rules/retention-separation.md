---
name: retention-separation
description: Permanent project constraint — keep legal retention and consent-based processing logically separate. Consent withdrawal does not trigger instant deletion.
---

# Rule: Legal Retention and Consent Processing Separation

## Constraint
Legal retention obligations and consent-based processing are separate concerns. Withdrawing consent stops processing but does not automatically delete data subject to legal retention.

## Requirements
1. **Consent withdrawal** → processing stopped flag; data may be retained for legal reasons.
2. **Deletion request** → separate from withdrawal; subject to legal retention schedule.
3. **Legal retention** → verified retention period (e.g., seven years per DPDP Rules — verify against primary sources).
4. **Audit events** distinguish between "processing stopped" and "data deleted."
5. **No instant deletion claims** — simulated deletion is not verified real-world erasure.
6. **Retention flag** on consent records; access restricted to compliance/audit roles.

## Enforcement
- `consent-lifecycle-engineering` skill defines the state machine.
- `privacy-security-reviewer` verifies separation (read-only).
- `backend-engineer` implements separate withdrawal and deletion flows.
