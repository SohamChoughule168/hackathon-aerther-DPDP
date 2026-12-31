---
name: fiduciary-simulator-testing
description: Enterprise fiduciary webhook simulator testing patterns for Reliance, BEST, and Tata. Use when implementing simulator behavior, webhook delivery testing, HMAC verification, idempotency, retry, and acknowledgement flows.
---

# Fiduciary Simulator Testing

## When to activate
Use this skill whenever a task involves testing fiduciary webhook simulators (Reliance Jio/Retail, BEST Transit/Power, Tata Neu/Power), webhook delivery, HMAC verification, idempotency, retry handling, or acknowledgement flows.

## Simulated organizations (simulators only — never claim real integration)

| Simulator | Sector | Purpose |
|-----------|--------|---------|
| Reliance | Jio / Retail | Telecom and retail data fiduciary simulator |
| BEST | Transit / Power | Mumbai transport and power utility simulator |
| Tata | Neu / Power | Tata Neu and Tata Power simulator |

## Simulator behavior to implement

1. **Receive consent webhooks** from the Consent Manager backend.
2. **Sign outgoing webhooks** with HMAC-SHA256 (shared secret per fiduciary).
3. **Acknowledge consent withdrawal** webhooks with signed acknowledgement.
4. **Simulate processing stopped** after verified withdrawal.
5. **Simulate deletion requests** (not real deletion — simulated only).
6. **Return audit-relevant events** for the Consent Manager to record.

## Webhook delivery testing

| Test case | Expected behavior |
|-----------|-------------------|
| Valid signed webhook | Accepted (200), state transition applied |
| Invalid signature | Rejected (401), no state change |
| Missing signature header | Rejected (401) |
| Expired timestamp (>5 min) | Rejected (401) |
| Replay (duplicate webhook-id) | Rejected (409), cached response returned |
| Idempotent re-delivery | Same result, no duplicate processing |
| 5xx backend error | Fiduciary retries with exponential backoff |
| Network error | Fiduciary retries with jitter |
| Max retries exceeded | Dead-letter queue, alert |
| Acknowledgement missing | Withdrawal stays in `withdrawal_requested` |

## HMAC verification testing

1. **Known test vector**: Shared secret + known payload → expected signature.
2. **Tampered payload**: Valid signature on modified body → rejected.
3. **Wrong secret**: Signature generated with different key → rejected.
4. **Constant-time comparison**: Verify timing attack resistance (documented).

## Idempotency testing

1. **Same idempotency-key, same payload** → identical response, single state change.
2. **Same idempotency-key, different payload** → rejected (409 conflict).
3. **New idempotency-key** → processed normally.

## Retry testing

1. **Transient failure** (503) → fiduciary retries with backoff.
2. **Permanent failure** (400/401) → no retry, dead-letter.
3. **Max retry count** → dead-letter queue entry.
4. **Successful retry** → idempotent processing, no duplicate.

## Acknowledgement testing

1. **Withdrawal webhook sent** → fiduciary acknowledges with signed webhook.
2. **Acknowledgement verified** → consent transitions to `withdrawal_acknowledged`.
3. **No acknowledgement** → withdrawal stays `withdrawal_requested`, retry scheduled.
4. **Tampered acknowledgement** → rejected, not applied.

## Test data policy

- No real Aadhaar, PAN, phone, or bank data in test fixtures.
- Use synthetic consent IDs and internal UUIDs only.
- Test webhook secrets are test-only values (not production).

## Security
- Simulators are clearly marked as simulated.
- No real company names used as actual integration partners.
- Webhook signing keys in environment variables, never committed.
- Test fixtures exclude real PII.

## References
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
- signed-webhook-engineering skill (companion)
