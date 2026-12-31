---
name: ai-application-security
description: AI application security procedures adapted from OWASP Secure Agent Playbook (AISVS 13-category standard and LLM risk assessment). Use when reviewing Gemini API integration, privacy notice analysis, and multimodal document intelligence for security.
---

# AI Application Security

## Source Attribution

Procedures adapted from **OWASP Secure Agent Playbook** — "Play: AI Security Verification Standard (AISVS)" and "Play: LLM Risk Assessment" (https://github.com/OWASP/secure-agent-playbook). Uses OWASP AI Security Verification Standard 13-category framework and OWASP Top 10 for LLM Applications 2025. Original OWASP attribution and licence preserved. No OWASP code copied.

## When to activate

Use this skill when:
- Reviewing Gemini API integration (multimodal document/image analysis)
- Auditing privacy notice analyzer for AI security risks
- Evaluating structured JSON extraction and confidence scoring
- Reviewing AI output validation and human review workflows
- Assessing LLM security (prompt injection, data disclosure, excessive agency)

## AISVS 13-category review (applied to Gemini privacy notice analyzer)

| Category | Review Focus |
|----------|-------------|
| 1. Training Data Governance | N/A (third-party model — no training data) |
| 2. User Input Validation | Input sanitization for notice text/screenshots |
| 3. Model Lifecycle Management | Model version pinning, API key management |
| 4. Infrastructure & Deployment | Backend-only Gemini calls, no frontend exposure |
| 5. Access Control & Identity | API key in env vars, least privilege |
| 6. Supply Chain Security | Gemini API dependency, SDK integrity |
| 7. Model Behavior & Output Control | Structured JSON output, confidence levels |
| 8. Privacy & Data Protection | PII redaction before sending to Gemini |
| 9. Security Monitoring | AI analysis logging (no PII), anomaly detection |
| 10. Human Oversight & Governance | Human review gate for legal interpretations |
| 11. Incident Response | AI security incident procedures |
| 12. Compliance & Legal | DPDP compliance, not certified legal advice |
| 13. Penetration Testing & Validation | Prompt injection testing, adversarial inputs |

## OWASP Top 10 for LLM Applications 2025 — applied

| LLM Risk | Relevance to Privacy Notice Analyzer | Mitigation |
|----------|-------------------------------------|------------|
| LLM01: Prompt Injection | User-uploaded documents could contain injection payloads | Input sanitization, output validation |
| LLM02: Sensitive Information Disclosure | PII sent to Gemini could be disclosed | Redact PII before sending, backend-only calls |
| LLM05: Improper Output Handling | Unstructured AI output could cause issues | Structured JSON schema, validation |
| LLM06: Excessive Agency | Gemini should not take actions, only analyze | Read-only analysis, no tool use |
| LLM07: System Prompt Leakage | System prompt could be extracted | No secrets in prompt, injection resistance |
| LLM09: Misinformation | AI analysis could be wrong legally | Confidence scores, human review required |

## AI security constraints (this project)

- **Never send raw Aadhaar, PAN, or bank data to Gemini**
- **Send only minimum necessary** (redacted notice text, relevant screenshot regions)
- **Gemini API key in environment variables (backend-only)**
- **Human review required for legal interpretations** (confidence < 0.7 or risk > 0.7)
- **Never claim certified legal advice** — screening aid only
- **No raw PII in AI analysis logs**

## Output format

```
## AI Application Security Review: [Component]

### AISVS Categories Reviewed
| Category | Status | Issues |

### OWASP LLM Top 10 Assessment
| Risk | Relevance | Mitigation | Status |

### Findings
[Standard finding template per issue]

### Recommendations
[Prioritized list]
```

## References

- OWASP Secure Agent Playbook: https://github.com/OWASP/secure-agent-playbook
- OWASP AI Security Verification Standard (AISVS)
- OWASP Top 10 for LLM Applications 2025
- Google Gemini API documentation
- Blueprint: Citizen-First DPDP Consent Manager (Aether'27)
