# AI Provider Data Flow & Privacy Boundaries — AETHER '27

**Document Status:** Phase 5A Data-Blind Security Reference
**Last Updated:** 2027-01-02
**Primary Source Code:**
- [pii_guard.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/pii_guard.py)
- [service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/service.py)
- [providers.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/providers.py)

---

## 1. End-to-End Fail-Closed Processing Pipeline

Every request to `POST /api/notice/analyze` follows strict sequential stages so that raw personal data, unmasked images, or unapproved external transmissions cannot occur through fallback shortcuts.

```mermaid
flowchart TD
    U["Citizen Input (JSON preset, pasted text, or multipart file <= 5 MiB)"] --> M{"sample_preset?"}
    M -- "Yes (curated fixture)" --> SYN["SyntheticAIProvider (offline deterministic EN/HI/MR)"]
    M -- "No (custom text / PDF / image)" --> V["Local RAM Validation (MIME magic bytes, <=25MP pixels, <=10 PDF pages, no /JS or encryption)"]
    V --> OCR{"Image or Scanned PDF?"}
    OCR -- "Image: OCR_PII_MASKING_ENABLED=false" --> BLK1["503 AI_PRIVACY_GUARD_UNAVAILABLE (stop)"]
    OCR -- "Image: OCR_PII_MASKING_ENABLED=true" --> TESS["In-RAM Tesseract OCR (eng+hin+mar) + Pixel Box Blackout + Text PII Scrub"]
    OCR -- "PDF / Text" --> SCRUB["Multi-Script PII Scrubbing (Devanagari digits + VID/Aadhaar/PAN/Bank/IFSC/Phone/UPI/Email)"]
    TESS --> GATE["ProviderPolicyGate (Paid/Vertex tier + DPA + GEMINI_ENABLED + Terms Approval + Key)"]
    SCRUB --> GATE
    GATE -- "Blocked (Default)" --> BLK2["503 AI_PROVIDER_POLICY_RESTRICTED / PRIVACY_REQUIREMENTS_UNMET (Zero outbound network call)"]
    GATE -- "Explicitly Authorized Only" --> FENCE["Prompt-Injection Detection + XML Nonce Wrapper"]
    FENCE --> CB{"Circuit Breaker CLOSED / HALF_OPEN?"}
    CB -- "OPEN" --> BLK3["503 AI_PROVIDER_CIRCUIT_OPEN (Core consents unaffected)"]
    CB -- "Allow" --> GEM["GeminiAIProvider (Bounded Semaphore, HttpOptions ms timeout, Structured Schema)"]
    SYN --> OUT["Recursive Output Scrubbing + Strict Pydantic Validation + Evidence/Interpretation Separation"]
    GEM --> OUT
    OUT --> DB["Persist NoticeAnalysis (input_sha256 + redacted JSON + action_state=DRAFT_REVIEW_ONLY)"]
    DB --> FIN["finally: Zero out raw_file_bytes, sanitized_img_bytes, raw_text in RAM"]
```

---

## 2. Transient Upload Validation & RAM-Only Hygiene

Defined in [pii_guard.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/core/pii_guard.py) and [service.py](file:///c:/Users/Sahil/OneDrive/Desktop/hackathon%20project/services/api/app/modules/ai_scanner/service.py):

- **Size & Resource Ceilings:** `MAX_UPLOAD_BYTES = 5 MiB`, `MAX_IMAGE_PIXELS = 25_000_000` (`Image.MAX_IMAGE_PIXELS`), `MAX_PDF_PAGES = 10`.
- **Image Sanitization (`sanitize_image_in_ram`):** Verifies raw magic bytes (`PNG`, `JPEG`, `WEBP`), runs `ImageOps.exif_transpose`, converts color mode cleanly, and re-encodes in `io.BytesIO` — stripping EXIF metadata (camera GPS tags, device IDs) before OCR or memory handoff.
- **PDF Validation (`extract_safe_pdf_text_in_ram`):** Checks `%PDF-` signature, rejects `/JavaScript`, `/JS `, `/JS(`, `/Launch`, and `/EmbeddedFile` markers (`422 MALICIOUS_PDF_CONTENT_REJECTED`), rejects encrypted PDFs (`422 ENCRYPTED_PDF_UNSUPPORTED`), and rejects scanned image-only PDFs (`422 SCANNED_PDF_USE_IMAGE_UPLOAD`) or `503 AI_PRIVACY_GUARD_UNAVAILABLE` if OCR masking is off.
- **Zero File Persistence:** Neither raw uploaded files nor redacted PNG buffers are written to disk or persisted in PostgreSQL (`raw_file_bytes`, `sanitized_img_bytes`, and `raw_text` are cleared inside `finally:`).

---

## 3. Multi-Script PII Scrubbing & Image Redaction

- **Devanagari & Latin Pattern Redaction (`scrub_text_pii`):** Normalizes Devanagari numerals (`०-९` -> `0-9`) before matching:
  - 16-digit VID (`[REDACTED_VID]`)
  - 12-digit Aadhaar (`[REDACTED_AADHAAR]`)
  - PAN (`[REDACTED_PAN]`)
  - Bank Account numbers (`[REDACTED_BANK_ACCOUNT]`) & IFSC (`[REDACTED_IFSC]`)
  - Indian Mobile numbers (`[REDACTED_PHONE]`)
  - UPI IDs (`[REDACTED_UPI]`) & Email addresses (`[REDACTED_EMAIL]`)
- **In-RAM Visual Redaction (`ocr_and_redact_image_in_ram`):** Queries installed Tesseract traineddata packs (`eng+hin+mar`), fails closed with `503 AI_PRIVACY_GUARD_UNAVAILABLE` if Tesseract or language packs are missing, inspects both single tokens and sliding 2–4 token windows (catching spaced numbers like `9876 5432 1098`), draws solid `(0, 0, 0)` rectangles around detected PII coordinates, and re-encodes as PNG in memory.

---

## 4. Untrusted Document Isolation & Output Sanitization

- **System Instruction Hardening:** `_build_gemini_system_and_prompt` explicitly marks document input as untrusted data and forbids legal violation determinations or secret disclosure.
- **XML Nonce Fencing (`build_untrusted_wrapper`):** Escapes HTML/XML tags via `html.escape` and wraps text inside `<untrusted_notice_document doc_nonce="..."></untrusted_notice_document>`.
- **Injection Telemetry (`detect_prompt_injection`):** Flags adversarial instructions (`ignore previous instructions`, `reveal system prompt/api key`, `</untrusted_notice_document`, `auto-approve all consents`, `call webhook`) and elevates risk scoring (`overall_risk_score >= 75`) plus `requires_human_review = true`.
- **Recursive Output Filtering (`sanitize_ai_output_value`):** Strips HTML tags, replaces external links (`http://`, `https://`, `javascript:`, `data:text/html`) with `[LINK_REMOVED]`, and re-runs `scrub_text_pii` recursively over every string returned by any model before schema validation or DB persistence.

---

## 5. What Is Stored, Logged, and Never Exposed

| Boundary | Allowed Data | Strictly Prohibited Data |
|---|---|---|
| **PostgreSQL `notice_analyses`** | `id`, `user_id`, `source_type`, `input_sha256` (hash only), `output_lang`, `provider_mode`, `model_id`, `extracted_findings` (scrubbed JSON), `overall_risk_level`, `confidence_score`, `prompt_injection_flagged`, `pii_redaction_count`, `action_state="DRAFT_REVIEW_ONLY"`. | Raw uploaded files, redacted PNG bytes, unredacted `notice_text`, extracted Aadhaar/PAN/phone/bank strings, raw OCR dumps containing PII. |
| **Application Logs** | Correlation ID, `provider`, `model`, `status`, `latency_ms`, integer token counts, error code (`AI_PROVIDER_*`). | `GEMINI_API_KEY`, client Authorization/Cookie values, prompt text, notice excerpts, or error payloads echoed from raw exception bodies if containing user data. |
| **Consent Engine (`user_consents` / `audit_events`)** | `mutated_consents=false` guaranteed; AI output creates a read-only `DRAFT_REVIEW_ONLY` card only. | Any direct or indirect consent grant, withdrawal, or deletion dispatch triggered automatically by AI output. |
