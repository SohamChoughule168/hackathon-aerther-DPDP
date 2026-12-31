# Consent Lifecycle — State Machine

**Status:** Design document (pre-implementation). Based on `consent-lifecycle-engineering` skill.

## State Machine

```
GRANTED ── withdrawal requested ──► WITHDRAWAL_PENDING
   │                                      │
   │                                      ▼ (fiduciary acknowledges)
   │                              WITHDRAWAL_ACKNOWLEDGED
   │                                      │
   │                                      ▼ (processing halted)
   └────────────────────── PROCESSING_STOPPED ◄─────────────────┘
                                                           │
                                                           ▼ (deletion requested)
                                                     DELETION_REQUESTED
                                                           │
                                                           ▼ (legal retention applies)
                                                    LEGAL_RETENTION

Every transition creates an audit event.
```

## States and Transitions

| State | Meaning | Transition Trigger | Next State |
|-------|---------|-------------------|------------|
| `consent_granted` | Consent given explicitly | Withdrawal requested | `withdrawal_requested` |
| `withdrawal_requested` | One-tap withdrawal initiated | Fiduciary ack received | `withdrawal_acknowledged` |
| `withdrawal_acknowledged` | Withdrawal verified via signed webhook | Processing halted | `processing_stopped` |
| `processing_stopped` | Processing ceased for this consent | Deletion requested | `deletion_requested` |
| `deletion_requested` | Data principal requested deletion | Legal retention applies | `legal_retention` |
| `legal_retention` | Data retained for legal reasons | Retention period expires | (scheduled deletion) |

## Critical Rules
1. **Withdrawal ≠ instant deletion** — deletion is a separate request
2. **Every transition creates an audit event** (tamper-evident)
3. **Withdrawal must be as easy as granting** (one-tap)
4. **Acknowledgement must be HMAC-verified** before state transition
5. **Legal retention separate from consent processing**

## Audit Event Fields
- event_type, actor, timestamp, consent_id, before_state, after_state, signature
