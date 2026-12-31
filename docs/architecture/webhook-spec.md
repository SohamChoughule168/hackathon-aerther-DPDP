# Signed Webhook Specification

**Status:** Design document (pre-implementation). Based on `signed-webhook-engineering` skill.

## Signature Format
```
X-Webhook-Signature: t=<timestamp>,v1=<hex-hmac-sha256>
```

## Signing (Fiduciary Simulator)
1. Shared secret key per fiduciary (environment variable)
2. `signature = HMAC-SHA256(secret_key, f"{timestamp}.{payload_body}")`
3. Header: `t=<unix_timestamp>,v1=<signature>`

## Verification (Consent Manager Backend)
1. Extract `t` and `v1` from header
2. Recompute HMAC-SHA256(secret_key, f"{t}.{body}")
3. Constant-time compare with `v1`
4. Reject if missing, malformed, or mismatched

## Security Controls
| Control | Implementation |
|---------|---------------|
| Timestamp validation | Reject if outside ±5 minute window |
| Replay protection | Nonce cache (webhook-id) with TTL |
| Idempotency | Idempotency-key deduplication |
| Retry handling | Exponential backoff + jitter (max 5 attempts) |
| Acknowledgement | Signed webhook acknowledgement for withdrawals |

## Webhook Event Types
- `consent.received` — fiduciary received consent grant
- `consent.acknowledged` — fiduciary acknowledged consent
- `withdrawal.received` — fiduciary received withdrawal request
- `withdrawal.acknowledged` — fiduciary acknowledged withdrawal
- `processing.stopped` — fiduciary confirmed processing stopped
- `deletion.received` — fiduciary received deletion request

## Fiduciary Simulators (simulated only — never real integration)
- Reliance (Jio/Retail)
- BEST (Transit/Power)
- Tata (Neu/Power)
