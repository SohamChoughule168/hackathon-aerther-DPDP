---
name: consent-lifecycle-engineering
description: Consent lifecycle state machine and engineering patterns for the DPDP Consent Manager. Use when implementing consent grant, withdrawal, acknowledgement, processing cessation, deletion, legal retention, and audit events.
---

# Consent Lifecycle Engineering

## When to activate
Use this skill whenever a task involves designing or implementing consent state transitions, consent withdrawal flows, acknowledgement handling, or audit event creation for the Consent Manager.

## Consent lifecycle states

```
GRANTED → (withdrawal requested) → WITHDRAWAL_PENDING
                                          ↓
                                  (fiduciary acknowledges)
GRANTED ← (acknowledged) ← WITHDRAWN ← PROCESSING_STOPPED
```

Full lifecycle:

| State | Meaning | Transition trigger |
|-------|---------|-------------------|
| `consent_granted` | Data principal has given consent for a purpose | Consent capture (explicit, unbundled, un-pre-ticked) |
| `withdrawal_requested` | Data principal has requested withdrawal | One-tap withdrawal action |
| `withdrawal_acknowledged` | Fiduciary has acknowledged the withdrawal | Signed webhook acknowledgement received |
| `processing_stopped` | Processing for that consent has ceased | Backend halts processing |
| `deletion_requested` | Data principal has requested data deletion | Separate deletion request (not automatic) |
| `legal_retention` | Data retained for legal reasons despite withdrawal | Legal retention schedule applies |
| `audit_event_created` | Immutable audit record written | Every state transition creates an audit event |

## Critical rules

1. **Consent withdrawal ≠ instant deletion.** Withdrawal stops processing. Deletion is a separate request subject to legal retention.
2. **Every state transition creates an audit event.** Audit events are append-only and tamper-evident.
3. **Withdrawal must be as easy as granting.** One-tap withdrawal (blueprint requirement).
4. **Acknowledgement verification required.** Fiduciary webhook acknowledgement must be HMAC-verified before marking `withdrawal_acknowledged`.
5. **Legal retention and consent-based processing are separate.** Retention may continue after withdrawal for legal obligations.
6. **No real deletion claims.** Simulated deletion is not verified real-world erasure.

## Implementation patterns

### Consent grant
- Explicit, specific, informed consent (unbundled, no pre-ticked boxes)
- Record: data principal ID, purpose, scope, timestamp, legal basis
- Return consent receipt with reference ID

### Consent withdrawal
- One-tap action in citizen UI
- Create `withdrawal_requested` record
- Notify fiduciary via signed webhook
- Await acknowledgement

### Acknowledgement
- Fiduciary responds with HMAC-signed webhook
- Verify signature, timestamp, nonce
- Transition to `withdrawal_acknowledged`

### Processing stopped
- Backend halts all processing for the withdrawn consent
- Log audit event

### Deletion request
- Separate from withdrawal
- Subject to legal retention schedule
- Not automatic or instant

### Legal retention
- Retention flag on consent record
- Retain per legal schedule (verify: seven years)
- Access restricted to compliance/audit roles

### Audit event creation
- Immutable, append-only
- Fields: event type, actor, timestamp, consent ID, before/after state, signature
- Tamper-evident (hash chain or signed log)

## Security
- Audit events must be tamper-evident.
- Withdrawal and deletion are separate endpoints.
- No real-world deletion claims.

## References
- DPDP Act, 2023; DPDP Rules, 2025; Rule 4
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
