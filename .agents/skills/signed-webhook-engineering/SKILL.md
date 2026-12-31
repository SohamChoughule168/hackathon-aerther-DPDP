---
name: signed-webhook-engineering
description: Signed webhook engineering patterns for fiduciary webhook simulators. Use when implementing HMAC signing, verification, timestamp validation, replay protection, idempotency, retry handling, and acknowledgement verification.
---

# Signed Webhook Engineering

## When to activate
Use this skill whenever a task involves designing or implementing webhook delivery or consumption between the Consent Manager backend and enterprise fiduciary simulators (Reliance, BEST, Tata).

## HMAC signing and verification

1. **Signing key**: Each fiduciary simulator shares a secret signing key with the Consent Manager (out of band, via environment variables).
2. **Signature algorithm**: HMAC-SHA256 over the webhook payload body.
3. **Header**: `X-Webhook-Signature: t=<timestamp>,v1=<hex-hmac>`.
4. **Verification**: Recompute HMAC over body using shared key; compare using constant-time comparison.
5. **Reject** if signature missing, malformed, or does not match.

### Signing (fiduciary simulator)
```
payload = JSON webhook body
timestamp = current Unix time
signature = HMAC-SHA256(secret_key, f"{timestamp}.{payload}")
header = f"t={timestamp},v1={signature}"
```

### Verification (Consent Manager backend)
1. Extract `t` and `v1` from `X-Webhook-Signature`.
2. Recompute `HMAC-SHA256(secret_key, f"{t}.{body}")`.
3. Constant-time compare with `v1`.
4. If mismatch → reject webhook (401).

## Timestamp validation

1. Webhook must include a timestamp in the signature header.
2. Backend rejects webhooks with timestamps outside a tolerance window (e.g., ±5 minutes).
3. Prevents replay of old webhooks.

## Replay protection

1. Each webhook includes a unique `webhook-id` (nonce).
2. Backend maintains a short-term cache of received webhook IDs.
3. Duplicate `webhook-id` within the window → reject as replay.
4. Cache TTL matches the timestamp tolerance window.

## Idempotency

1. Each webhook carries an `idempotency-key`.
2. Backend records processed idempotency keys.
3. Re-delivery with same key → return cached response, do not reprocess.
4. Ensures exactly-once processing semantics for consent state changes.

## Retry handling

1. Fiduciary simulator retries on transient failures (5xx, network errors).
2. Exponential backoff with jitter.
3. Max retry limit (e.g., 5 attempts).
4. Dead-letter queue for permanently failed webhooks.
5. Backend must be idempotent to safely handle retries.

## Acknowledgement verification

1. Fiduciary acknowledges receipt of consent withdrawal webhook.
2. Acknowledgement is itself a signed webhook (HMAC-verified).
3. Backend transitions consent to `withdrawal_acknowledged` only after verified acknowledgement.
4. Unacknowledged withdrawals remain in `withdrawal_requested` state with retry logic.

## Webhook event types

| Event | Purpose |
|-------|---------|
| `consent.received` | Fiduciary received consent grant |
| `consent.acknowledged` | Fiduciary acknowledged consent |
| `withdrawal.received` | Fiduciary received withdrawal request |
| `withdrawal.acknowledged` | Fiduciary acknowledged withdrawal |
| `processing.stopped` | Fiduciary confirmed processing stopped |
| `deletion.received` | Fiduciary received deletion request |

## Security
- Signing keys in environment variables only.
- Constant-time signature comparison.
- Timestamp tolerance + nonce replay cache.
- Idempotency keys for exactly-once processing.
- Webhook simulators are simulated — no real company integration claims.

## References
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
- HMAC-SHA256 (RFC 4231)
