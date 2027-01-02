# AI Provider Reliability & Failure Handling — AETHER '27

**Document Status:** Phase 5A Production Reliability Reference
**Date:** 2027-01-02
**Primary Source Code:** [providers.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/providers.py), [main.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/main.py)

---

## 1. Fault-Isolation Guarantee

Consent granting, Section 6 withdrawal, Section 7(a) cessation indication, PostgreSQL outbox dispatches, webhook HMAC ACKs, and SHA-256/Ed25519 audit exports have **zero runtime dependency** on external AI availability. If the external AI provider experiences rate limits, timeouts, invalid responses, or a tripped circuit breaker, core privacy operations continue unaffected and curated synthetic demo presets continue functioning offline.

---

## 2. Reliability Controls Matrix

| Control | Config Parameter & Default | Implementation Behavior |
|---|---|---|
| **Request Timeout** | `AI_REQUEST_TIMEOUT_SECONDS=15.0` | Passed to `types.HttpOptions(timeout=ms)` AND wrapped in `asyncio.wait_for(..., timeout=s)` so stalled sockets never hang FastAPI workers. Exceeding maps to `504 AI_PROVIDER_TIMEOUT`. |
| **Concurrency Cap** | `AI_CONCURRENCY_LIMIT=4` | Per-provider `asyncio.Semaphore` caps parallel outbound Gemini invocations per API worker process. |
| **Bounded Exponential Backoff + Jitter** | `AI_MAX_RETRIES=2` | Max `1 + 2 = 3` attempts; sleeps `min(2.0, 0.25 * 2^attempt) + uniform(0.02, 0.15)` seconds between transient attempts. |
| **Strict Retry Classification** | Transient codes `{408, 429, 500, 502, 503, 504}`, `TimeoutError`, `ConnectionError` | Retries **only** transient transport/rate-limit failures. Non-retryable `400`, `401`, `403`, `404`, `422`, `ProviderPolicyBlockedError`, and malformed schema `ValidationError` fail immediately on attempt 1 without wasting quota. |
| **Circuit Breaker** | `AI_CIRCUIT_BREAKER_THRESHOLD=3`, `AI_CIRCUIT_BREAKER_COOLDOWN_SECONDS=60.0` | Transitions `CLOSED` -> `OPEN` after `threshold` consecutive transient failures; fails fast with `503 AI_PROVIDER_CIRCUIT_OPEN` during cooldown; allows 1 `HALF_OPEN` probe after cooldown. |
| **Cancellation Safety** | Standard `asyncio.CancelledError` | Re-raised immediately without counting as an upstream provider fault or holding semaphore slots. |
| **Graceful Shutdown** | `FastAPI` lifespan `yield` exit | Invokes `await get_ai_registry().aclose()` on shutdown, cleanly closing `client.aio.aclose()` and `client.close()`. |
| **Fail-Closed Fallback Prohibition** | Non-configurable | Neither policy rejection nor upstream outage falls back to unpaid `free_unpaid`, unmasked transmission, or fake heuristic scanning of arbitrary user documents. |

---

## 3. Normalized Error Mapping

| Condition | HTTP Status | Error Code | Operator / Citizen Action |
|---|---|---|---|
| Missing OCR masking on image/scanned PDF | `503` | `AI_PRIVACY_GUARD_UNAVAILABLE` | Enable Tesseract `eng+hin+mar` runtime (`OCR_PII_MASKING_ENABLED=true`) or use synthetic presets. |
| Unverified DPA / non-paid tier | `503` | `AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET` | Requires `paid_api`/`vertex_zdr` + `AI_DPA_VERIFIED=true`. |
| Gemini disabled or Terms gate unapproved | `503` | `AI_PROVIDER_POLICY_RESTRICTED` | Blocked per Gemini Terms assessment unless adult/Vertex authorization configured. |
| Missing `GEMINI_API_KEY` or `GEMINI_MODEL_ID` | `503` | `AI_PROVIDER_UNCONFIGURED` | Supply backend environment credential if authorized. |
| Circuit breaker tripped | `503` | `AI_PROVIDER_CIRCUIT_OPEN` | Wait for cooldown recovery; synthetic presets & consent lifecycle remain operational. |
| Upstream 429 rate limit exhausted | `503` | `AI_PROVIDER_RATE_LIMITED` | Retry later with backoff. |
| Request exceeded deadline | `504` | `AI_PROVIDER_TIMEOUT` | Upstream slow/unresponsive; retry later. |
| Invalid JSON / schema violation | `502` | `AI_PROVIDER_INVALID_OUTPUT` | Rejected untrusted model response safely; manual review required. |
