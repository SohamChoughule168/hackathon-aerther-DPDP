---
name: no-fake-claims
description: Permanent project constraint — never claim real company integration, real deletion, or registered Consent Manager status. This is a hackathon prototype.
---

# Rule: No False Claims

## Constraint
This is a functional hackathon prototype, not a production system. Never make false claims about integrations, deletions, or regulatory status.

## Requirements
1. **Never claim integration with a real company** when using a simulator (Reliance, BEST, Tata are simulators).
2. **Never claim simulated deletion is verified real-world erasure.**
3. **Never describe the prototype as a registered Consent Manager** (not registered with MeitY or the Data Protection Board).
4. **Never equate consent withdrawal with unconditional instant deletion** (withdrawal stops processing; deletion is separate, subject to legal retention).
5. **Keep legal retention and consent-based processing logically separate.**
6. **Mark all fiduciary integrations as simulated** in UI and documentation.
7. **Do not reproduce unsupported legal claims** — cite official sources only.

## Enforcement
- `privacy-security-reviewer` reviews all claims (read-only).
- `dpdp-researcher` verifies regulatory claims against primary sources.
- All agents must flag any false claims.
