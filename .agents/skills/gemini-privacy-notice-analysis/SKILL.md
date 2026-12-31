---
name: gemini-privacy-notice-analysis
description: Gemini-powered privacy notice and screenshot analysis patterns. Use when implementing image/document extraction, bundled-consent detection, pre-ticked checkbox detection, excessive data collection detection, structured JSON output, confidence levels, and human review workflows.
---

# Gemini Privacy Notice Analysis

## When to activate
Use this skill whenever a task involves designing or implementing AI-powered privacy notice scanning, screenshot analysis, or multimodal document intelligence for the Citizen-First DPDP Consent Manager.

## Gemini API integration

1. **Model**: Google Gemini (multimodal — text + image + document).
2. **Input**: Privacy notice text, PDF documents, or screenshots (PNG/JPG).
3. **Output**: Structured JSON with detected issues, confidence levels, and recommendations.
4. **Languages**: English, Hindi, Marathi privacy notices.

## Detection capabilities

| Detection | What to look for | Output field |
|-----------|-----------------|-------------|
| Bundled consent | Multiple purposes combined in one consent request | `bundled_consent: boolean, purposes: []` |
| Pre-ticked checkbox | Consent options pre-selected by default | `pre_ticked: boolean, elements: []` |
| Excessive data collection | Collecting more data than necessary for stated purpose | `excessive_collection: boolean, fields: []` |
| Unclear purpose | Vague or ambiguous purpose statements | `unclear_purpose: boolean` |
| Missing withdrawal | No clear consent withdrawal mechanism | `missing_withdrawal: boolean` |

## Structured JSON output schema

```json
{
  "document_id": "string",
  "language": "en|hi|mr",
  "analysis_timestamp": "ISO8601",
  "detected_issues": [
    {
      "type": "bundled_consent|pre_ticked|excessive_collection|unclear_purpose|missing_withdrawal",
      "severity": "low|medium|high|critical",
      "confidence": 0.0-1.0,
      "description": "string",
      "location": "string",
      "evidence": "string",
      "recommendation": "string"
    }
  ],
  "overall_risk_score": 0.0-1.0,
  "requires_human_review": boolean,
  "human_review_reason": "string|null"
}
```

## Confidence and human review

1. **Confidence levels**: Every detection includes a confidence score (0.0–1.0).
2. **Human review required** when:
   - Confidence < 0.7 for any high/critical issue
   - Legal interpretation is needed
   - Overall risk score > 0.7
   - Multilingual content with translation uncertainty
3. **Never claim certified legal advice.** Gemini output is a screening aid, not legal determination.
4. **Human reviewer must validate** all legal interpretations before acting.

## Data minimization for AI

1. **Never send raw Aadhaar, PAN, or bank data to Gemini.** Redact before sending.
2. **Send only the minimum necessary** — notice text and relevant screenshot regions.
3. **Do not store raw personal data** in AI analysis logs.
4. **All Gemini API keys in environment variables.**

## Implementation notes

- Citizen uploads screenshot or document → Gemini analyzes → returns JSON → UI displays findings with confidence
- Results displayed in citizen app with human review flag
- Audit event created for each analysis (no raw PII in audit)
- Multilingual: support EN/HI/MR document text

## Security
- API keys in environment variables only.
- No PII sent to external AI service.
- Human review gate for legal conclusions.
- Simulated analyzer — not certified legal advice.

## References
- Google Gemini API documentation
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
