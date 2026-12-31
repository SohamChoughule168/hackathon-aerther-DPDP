# Gemini API Integration — Privacy Notice Analysis

**Status:** Design document (pre-implementation). Based on `gemini-privacy-notice-analysis` skill.

## Integration Design
- **Model:** Google Gemini (multimodal — text + image + document)
- **Input:** Privacy notice text, PDF, screenshots (PNG/JPG)
- **Output:** Structured JSON with detected issues, confidence levels, recommendations
- **Languages:** English, Hindi, Marathi
- **Routing:** All Gemini calls go through FastAPI backend (NOT frontend)

## Detection Capabilities
| Detection | Output Field |
|-----------|-------------|
| Bundled consent | `bundled_consent: boolean, purposes: []` |
| Pre-ticked checkbox | `pre_ticked: boolean, elements: []` |
| Excessive data collection | `excessive_collection: boolean, fields: []` |
| Unclear purpose | `unclear_purpose: boolean` |
| Missing withdrawal | `missing_withdrawal: boolean` |

## Data Minimization for AI
- NO raw Aadhaar, PAN, bank data sent to Gemini
- Send only minimum necessary (redacted notice text, relevant screenshot regions)
- Gemini API key in environment variables (backend-only)
- No raw PII in AI analysis logs

## Human Review
- Confidence score (0.0–1.0) on every detection
- Human review required when confidence < 0.7 for high/critical issues
- Human review required when overall risk score > 0.7
- Never claim certified legal advice — screening aid only

## References
- Google Gemini API documentation
- `gemini-privacy-notice-analysis` skill
