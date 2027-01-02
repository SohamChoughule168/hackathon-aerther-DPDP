# AI Provider Suitability Assessment — Google Gemini API & Citizen Workflow Gate

**Document Status:** Mandatory Pre-Integration Gate (Phase 5A)
**Assessment Date:** 2027-01-02
**Prepared For:** AETHER '27 — Citizen-First DPDP Consent Manager (Hackathon Prototype)
**Assessed Scope:** Submitting citizen-uploaded privacy notice screenshots, PDFs, and pasted policy text from `apps/citizen-web` (`/scanner`) through `services/api` to the Google Gemini API (`google-genai`).

> [!CAUTION]
> **Mandatory Technical Decision: Live Gemini Remains DISABLED for Ungated Citizen Uploads**
> Based on the official Gemini API Additional Terms of Service (`https://ai.google.dev/gemini-api/terms`) reviewed on `2027-01-02`, using the public Google Gemini Developer API inside an ungated, general Indian citizen-facing application is **NOT clearly permitted** due to explicit prohibitions covering general consumer clients and services likely to be accessed by individuals under 18. A Paid Billing Tier alone does **NOT** waive this restriction. Live Gemini calls remain disabled (`GEMINI_ENABLED=false`, `GEMINI_CITIZEN_WORKFLOW_APPROVED=false`, `AI_PROVIDER=synthetic`) by default.

---

## 1. Primary Sources Reviewed (`2027-01-02`)

| Primary Source | URL | Purpose in Assessment |
|---|---|---|
| Google Gemini API Additional Terms of Service | https://ai.google.dev/gemini-api/terms | Developer age (18+), API Client under-18 prohibition, business/developer vs consumer scope, EEA/UK/Switzerland rules, unpaid vs paid data logging & abuse monitoring. |
| Google Gemini API Key & Billing Documentation | https://ai.google.dev/gemini-api/docs/api-key | Distinction between Free/Unpaid Tier and Paid Tier (`Billing Enabled`) for model training, human review, and Cloud logging. |
| Google Gemini API Structured Output Documentation | https://ai.google.dev/gemini-api/docs/structured-output | Official `google-genai` SDK `response_mime_type="application/json"` + `response_schema` Pydantic schema enforcement. |
| Google Gemini API Available Regions Documentation | https://ai.google.dev/gemini-api/docs/available-regions | Verification of India availability, local billing (`UPI`/prepaid credits), and regional exemptions. |
| Google Gemini API Supported Models Documentation | https://ai.google.dev/gemini-api/docs/models | Active vs deprecated model verification (`gemini-2.5-flash` deprecated -> auto-routed to `gemini-3.5-flash-lite`; current active lines `gemini-3.5-flash-lite`, `gemini-3.8-flash`, Gemini 4 series). |
| Google Cloud Terms & Cloud Data Processing Addendum (CDPA) | https://cloud.google.com/terms | Enterprise Vertex AI governance, Zero Data Retention (ZDR) configuration requirements, CMA abuse-monitoring exemptions, and institutional under-18 structures. |

---

## 2. Detailed Regulatory & Contractual Evaluation

### 2.1 Audience & Age Restrictions (Decisive Blocker for Ungated Citizen Access)
- **Developer Eligibility:** Account holders creating API keys on Google AI Studio / Gemini API must be **18 years of age or older**.
- **API Client Prohibition:** The Gemini API Additional Terms prohibit using the Gemini Developer API as part of any website, application, or service ("API Clients") that is **directed towards or is likely to be accessed by individuals under the age of 18**.
- **Mismatch with Citizen-First DPDP Scope:** AETHER '27 demonstrates a general Indian citizen privacy manager (`UPI for Personal Data`). Under India's DPDP Act, 2023 (including Section 9 protections for children under 18), general citizen-facing portals are likely to be accessed by individuals under 18 unless strictly age-gated/verified to 18+ adults or restricted to internal DPO/adult operator use.
- **Consumer vs Business/Developer Boundary:** Public Gemini API terms position the developer API for developers building professional/business systems rather than acting as an uncontracted general consumer proxy.

### 2.2 Paid Tier vs Unpaid Tier (Why Billing Alone Does NOT Solve Suitability)

| Dimension | Unpaid (Free) Tier | Paid Tier (Self-Serve AI Studio Billing) | Enterprise Vertex AI (Google Cloud CMA + CDPA) |
|---|---|---|---|
| **ML Model Training on Prompts/Uploads** | **Permitted by Google** (inputs & outputs may train Google models). | **Excluded** from Google model training. | **Excluded** under Google Cloud Service Terms & CDPA. |
| **Human Review of Submitted Inputs** | **Yes** — human reviewers may read and annotate inputs. | Excluded for routine training; flagged safety/abuse triggers may still undergo safety review. | Governed by CMA + CDPA; enterprise customers can obtain abuse-logging exemptions. |
| **India Eligibility & Exemption** | Supported in India, **not** covered by EEA/UK/Switzerland no-training free-tier exception. | Supported in India (including UPI/prepaid Cloud Billing). | Supported (including Google Cloud India regions `asia-south1` Mumbai / `asia-south2` Delhi). |
| **Prompt/Response Retention** | Stored for product improvement & training. | Default abuse-monitoring retention (~55 days on `generateContent`; configurable windows; Search Grounding retains 30 days). | Transient caching disabled + ZDR achievable via explicit Vertex AI ZDR setup & CMA agreement. |
| **Under-18 / General Consumer Suitability** | **Prohibited.** | **Still restricted** by public Gemini API Additional Terms for ungated citizen apps likely accessed by minors. | Requires enterprise legal review, CMA + CDPA, and explicit age-verification/child-safety architecture if <18 access is possible. |

**Conclusion on Paid Billing:** Activating paid Cloud Billing on a standard Gemini API key (`GEMINI_TIER_MODE=paid_api`) is **necessary** to stop training/human review of prompts, **but NOT sufficient** to clear the Gemini API Additional Terms audience restriction (`<18` API Client prohibition) or achieve Zero Data Retention.

### 2.3 Model Lifecycle Finding (`gemini-2.5-flash` Deprecation)
Review of `https://ai.google.dev/gemini-api/docs/models` on `2027-01-02` confirmed:
- `gemini-2.5-flash` is officially **deprecated** and auto-routed to `gemini-3.5-flash-lite` (billed at `gemini-3.5-flash-lite` rates).
- `gemini-2.5-pro` is deprecated and auto-routed to `gemini-3.8-flash`.
- Therefore, Phase 5A updates default configuration templates away from `gemini-2.5-flash` to `gemini-3.8-flash` (with explicit model validation and environment override via `GEMINI_MODEL_ID`), preventing silent routing/billing surprises.

---

## 3. Required Written Provider Clarification / Contractual Arrangements Before Enabling Live Citizen Uploads

Before flipping `GEMINI_ENABLED=true` and `GEMINI_CITIZEN_WORKFLOW_APPROVED=true` for citizen-facing uploads in any real deployment, the following non-technical and contractual steps must be documented and signed off:

1. **Migration to Enterprise Vertex AI + Google Cloud Master Agreement (CMA):** Move off self-serve AI Studio API keys onto Google Cloud Vertex AI with an executed **Google Cloud Data Processing Addendum (CDPA)** as a Data Processor acting on behalf of the Consent Manager.
2. **Written Zero Data Retention (ZDR) & Abuse-Monitoring Exception:** Obtain approved Vertex AI ZDR configuration (`abuse monitoring opt-out` / zero prompt persistence) so transient scrubbed notice bytes and responses are never retained for 55–90 days outside India.
3. **India Data Residency Pinning:** Deploy regional Vertex AI endpoints (`asia-south1` Mumbai or `asia-south2` Delhi) to minimize cross-border transfer ambiguity and keep notice analysis inside India.
4. **Under-18 / General Audience Compliance Mechanism:** Either:
   - Restrict the live AI Notice Scanner to **verified 18+ adult Data Principals** (e.g., via DigiLocker/verified adult attestation outside this prototype) or **internal DPO/Auditor operators (`apps/admin-web`)**, **OR**
   - Obtain written confirmation/contractual addendum from Google Cloud Legal permitting the specific DPDP verifiable-adult-supervised screening flow.
5. **DPDP Notice Update:** Disclose the specific AI processor identity, Indian/regional processing endpoint, transient RAM scrubbing, and non-retention guarantees in the Consent Manager's own privacy notice before collecting custom notice submissions.

---

## 4. Alternative Provider & Self-Hosted Deployment Evaluation

Because the core architecture now uses a strict **`AIProvider`** interface and **`ProviderPolicyGate`**, future production operators can swap backends without changing citizen UI or consent storage:

| Candidate Architecture | Terms / Under-18 Fit | Data Residency & PII Risk | Pros | Cons / Why Not Active Now |
|---|---|---|---|---|
| **Current Default: `SyntheticAIProvider` (Offline Curated + Rule-Safe)** | 100% self-contained; zero third-party terms risk. | Zero external transmission (`0` third-party risk). | Always works offline without API keys; instant response; deterministic EN/HI/MR dark-pattern screening presets. | Fixed curated fixtures (`telecom_signup_dark_patterns`, `transit_app_excessive_gps`); cannot analyze arbitrary novel notices unless an approved external/local model is enabled. |
| **Vertex AI Enterprise Gemini (with CMA + CDPA + ZDR + India Region)** | Viable **only** after CMA/CDPA + ZDR + adult-only gate or written Google Cloud approval. | Data stays within `asia-south1`/`asia-south2`; no ML training on inputs. | Strong EN/HI/MR multimodal screenshot + PDF comprehension and native `response_schema` JSON enforcement. | Requires paid GCP Cloud Billing, enterprise DPA/ZDR approval, and age-gating legal review (none held by this hackathon team). |
| **Self-Hosted Open-Weight VLM/LLM in India VPC** (e.g., vLLM serving open-weight multimodal/text models such as Gemma 3 / Qwen2.5-VL inside Indian Kubernetes/GPU nodes) | **Strongest terms fit** — no public third-party API client `<18` restriction; governed solely by platform operator's own DPDP notice. | **100% sovereign in-VPC memory**; zero egress outside the Consent Manager boundary. | Eliminates third-party processor risk and external API outages; supports EN/HI/MR fine-tuning. | Requires dedicated GPU infrastructure (`VRAM >= 24 GB` for quantized multimodal models), Ops maintenance, and prompt-injection hardening—outside hackathon CI/Compose resource budget. |

*Note: Phase 5A preserves `SyntheticAIProvider` as the active default and builds the complete, policy-gated `GeminiAIProvider` adapter behind `ProviderPolicyGate` without silently substituting another unrequested external LLM vendor.*

---

## 5. Final Phase 5A Technical Decision & Enforcement Summary

1. **Public Citizen Custom Uploads (`POST /api/notice/analyze` with `file` or `notice_text`):** **BLOCKED FROM LIVE GEMINI BY DEFAULT.** `ProviderPolicyGate` enforces ALL of:
   - `AI_PROVIDER=gemini` (server-configured only; never accepted from frontend input)
   - `GEMINI_ENABLED=true`
   - `GEMINI_CITIZEN_WORKFLOW_APPROVED=true`
   - `GEMINI_TIER_MODE in {"paid_api", "vertex_zdr"}` AND `AI_DPA_VERIFIED=true`
   - `GEMINI_API_KEY` present in backend env
   - `OCR_PII_MASKING_ENABLED=true` for images or scanned PDFs
   If any check fails, the backend stops **before** making any network request and returns explicit `HTTP 503` (`AI_PRIVACY_GUARD_UNAVAILABLE`, `AI_PROVIDER_PRIVACY_REQUIREMENTS_UNMET`, or `AI_PROVIDER_POLICY_RESTRICTED`) — **never falling back to an unpaid/unsafe tier**.
2. **Curated Synthetic Demo Scanner (`sample_preset`):** Routed strictly to `SyntheticAIProvider` (`synthetic_demo_offline`), preserving full offline EN/HI/MR functionality on Screen 3 without API keys.
3. **Explicit Disclaimer:** This assessment is technical product and engineering governance analysis prepared from public Google documentation as of `2027-01-02`, not qualified legal counsel.
