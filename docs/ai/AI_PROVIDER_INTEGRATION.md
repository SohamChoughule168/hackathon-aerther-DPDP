# AI Provider Integration Specification — AETHER '27

**Document Status:** Phase 5A Implementation Reference
**Last Updated:** 2027-01-02
**Primary Source Code:**
- [providers.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/providers.py)
- [service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/service.py)
- [router.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/router.py)
- [config.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/config.py)
- [admin/router.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/admin/router.py)

---

## 1. Architecture Overview

The AI Notice Scanner separates vendor-specific SDK integration from the citizen privacy workflow through a server-managed provider abstraction in [providers.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/providers.py):

| Component | Responsibility |
|---|---|
| `AIProvider` (ABC) | Defines asynchronous `analyze(...)`, `health_check(settings)`, and `aclose()` contracts across providers. |
| `SyntheticAIProvider` | Serves curated offline multilingual (`en`, `hi`, `mr`) synthetic notice presets (`telecom_signup_dark_patterns`, `transit_app_excessive_gps`) with zero external network calls (`provider_mode="synthetic_demo_offline"`). |
| `GeminiAIProvider` | Hardened `google-genai` async SDK adapter (`client.aio.models.generate_content`) with strict Pydantic schema enforcement, millisecond HTTP timeouts + `asyncio.wait_for`, concurrency semaphore, jittered exponential backoff retries, and circuit breaker isolation. |
| `ProviderPolicyGate` | Evaluates OCR PII masking availability, paid/Vertex tier + DPA status (`paid_api` or `vertex_zdr` + `AI_DPA_VERIFIED=true`), server enablement (`AI_PROVIDER=gemini`, `GEMINI_ENABLED=true`), and Terms suitability (`GEMINI_CITIZEN_WORKFLOW_APPROVED=true`) **before** any external network call is created. |
| `AIProviderRegistry` (`get_ai_registry()`) | Singleton process registry binding `SyntheticAIProvider`, `GeminiAIProvider`, and a shared `CircuitBreaker`, shut down gracefully during FastAPI lifespan teardown via `await get_ai_registry().aclose()`. |

> [!IMPORTANT]
> **Actual Runtime Status:** Under default hackathon configuration (`AI_PROVIDER=synthetic`, `GEMINI_ENABLED=false`, `GEMINI_CITIZEN_WORKFLOW_APPROVED=false`, `AI_DPA_VERIFIED=false`), live external Gemini transmission is **disabled and policy-blocked fail-closed**. Only offline curated synthetic presets run on custom/demo scans unless all institutional/contractual gates documented in [AI_PROVIDER_SUITABILITY_ASSESSMENT.md](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/docs/ai/AI_PROVIDER_SUITABILITY_ASSESSMENT.md) are explicitly satisfied.

---

## 2. Server-Controlled Provider Configuration

Provider selection and eligibility are controlled exclusively by validated backend environment settings in [config.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/config.py):

- `AI_PROVIDER` (`"synthetic"` | `"gemini"`, default `"synthetic"`): Unknown values raise a startup/validation `ValueError`.
- `GEMINI_ENABLED` (bool, default `false`): Master technical switch for Gemini adapter execution.
- `GEMINI_CITIZEN_WORKFLOW_APPROVED` (bool, default `false`): Explicit Terms suitability gate reflecting the Google Gemini API Additional Terms under-18 / consumer API client restriction.
- `GEMINI_TIER_MODE` (default `"hackathon_synthetic_demo"`): Must be `"paid_api"` or `"vertex_zdr"` before custom transmission can pass.
- `AI_DPA_VERIFIED` (bool, default `false`): Confirms executed data-processing terms.
- `OCR_PII_MASKING_ENABLED` (bool, default `false` in app default / `true` where Tesseract `eng+hin+mar` runtime is verified): Required for image or scanned-PDF submissions.
- `GEMINI_API_KEY` (secret string, unset by default): Backend environment secret only; never logged, serialized, or sent to browser bundles.
- `GEMINI_MODEL_ID` (default `"gemini-3.8-flash"`): Configurable model identifier avoiding silent auto-routing from deprecated `gemini-2.5-*` models.
- `AI_REQUEST_TIMEOUT_SECONDS` (`15.0`), `AI_MAX_RETRIES` (`2`), `AI_CONCURRENCY_LIMIT` (`4`), `AI_CIRCUIT_BREAKER_THRESHOLD` (`3`), `AI_CIRCUIT_BREAKER_COOLDOWN_SECONDS` (`60.0`).

### Frontend Selection Prohibition
`NoticeJsonAnalyzeRequest` in [schemas.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/schemas.py) configures `ConfigDict(extra="forbid")`, and the manual JSON stream parser in [router.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/router.py) maps Pydantic `ValidationError` directly to `HTTP 422 VALIDATION_ERROR`. Any client attempt to inject `"provider": "gemini"` (or any unexpected field) is rejected cleanly.

---

## 3. Google GenAI SDK Integration Details

When `ProviderPolicyGate.evaluate_custom_submission(...)` passes, `GeminiAIProvider._invoke_sdk_once` configures the official `google-genai` client cleanly:

1. **System vs Untrusted Content Separation:** System rules are passed via `types.GenerateContentConfig(system_instruction=...)`; untrusted document text is passed inside a nonce-fenced `<untrusted_notice_document doc_nonce="...">` wrapper, accompanied (for redacted screenshots) by `types.Part.from_bytes(data=sanitized_img_bytes, mime_type="image/png")`.
2. **Native Structured Outputs:** Enforces `response_mime_type="application/json"` and `response_schema=GeminiStructuredExtraction` (`ConfigDict(extra="forbid")`), low randomness (`temperature=0.1`), and bounded output (`max_output_tokens=2048`).
3. **Request Correlation & Timeout:** Passes `types.HttpOptions(timeout=max(500, int(timeout_s * 1000)), headers={"X-Correlation-ID": correlation_id})` (converted carefully to SDK milliseconds) and enforces `asyncio.wait_for(..., timeout=timeout_s)`.
4. **Telemetry Without Secrets or Raw PII:** Captures `latency_ms` and redacted `usage_metadata` counts (`prompt_tokens`, `candidate_tokens`, `total_tokens`) on `ProviderInvocationResult` without logging prompt bodies or keys.
5. **Multilingual Evidence Separation:** Supports `en`, `hi`, and `mr` (`output_lang`) explanations while keeping verbatim `evidence_quote` passages distinct from `interpretation`, forcing `requires_human_review=true` whenever `output_lang in ("hi", "mr")`, `overall_risk_score >= 70`, `prompt_injection_flagged=true`, or any finding confidence falls below `0.70`.

---

## 4. API & UI Availability Transparency

- **Public Citizen Status Endpoint:** `GET /api/notice/provider-status` returns `AIProviderHealthResponse` (`active_provider`, `provider_mode`, `external_provider_enabled`, `citizen_workflow_approved`, `live_gemini_eligible`, `status`, `blocking_reasons`, `model_id`, `circuit_state`, `ocr_masking_enabled`, `ai_dpa_verified`, `gemini_tier_mode`, `terms_restriction_summary`) with zero secrets.
- **Admin Telemetry Endpoint:** `GET /api/admin/fiduciaries/health` embeds the live `ai_privacy_gate` summary including active mode, eligibility, blocking reasons, and circuit breaker state.
- **Citizen Screen 3 (`apps/citizen-web/src/app/scanner/page.tsx`):** Displays `data-testid="ai-provider-status-card"` (`External AI: DISABLED` vs `ENABLED`, OCR masking status, explicit blocking reasons when unavailable, `provider_mode` badge on analysis results, `confidence_limitations`, and non-mutating `DRAFT_REVIEW_ONLY` reminder). It never claims live Gemini execution when running in `synthetic_demo_offline` mode.

---

## 5. Controlled Live Verification Boundary

Automated regression tests (`services/api/tests/test_ai_scanner_privacy.py`) verify `GeminiAIProvider` schema enforcement, retries, rate-limit handling, timeouts, circuit breaking, and policy blocking deterministically using mocked `genai.Client` objects. An opt-in live test (`test_optional_controlled_live_gemini_synthetic_fixture`) remains explicitly `SKIPPED` unless all required environment flags (`AETHER_RUN_LIVE_GEMINI_TEST=1`, `AI_PROVIDER=gemini`, `GEMINI_ENABLED=true`, `GEMINI_CITIZEN_WORKFLOW_APPROVED=true`, `AI_DPA_VERIFIED=true`, `GEMINI_TIER_MODE in {"paid_api", "vertex_zdr"}`, and valid `GEMINI_API_KEY`) are provided by an authorized operator running on synthetic data.
