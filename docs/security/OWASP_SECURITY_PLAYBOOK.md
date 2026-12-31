# OWASP Secure Agent Playbook — Adapted Procedures

**Project:** Citizen-First DPDP Consent Manager (Aether'27)
**Source:** https://github.com/OWASP/secure-agent-playbook
**Date:** 31 December 2026

## Purpose

This document records the OWASP Secure Agent Playbook procedures adapted into project-local skills. No OWASP code, plugins, or datasets were copied. Only standalone play procedures were referenced and wrapped into SKILL.md format with attribution.

## Source Repository

- **URL:** https://github.com/OWASP/secure-agent-playbook
- **Owner:** OWASP
- **Licence:** OWASP licence (see repository LICENSE)
- **Maintenance:** Active OWASP project

## Plays Reviewed

| Play | File | Adapted Into | Status |
|------|------|-------------|--------|
| Agent Security Audit | plugins/ai-security-skills/plays/agent-security-audit.md | `api-security-review` skill + `security-audit` skill | Adapted |
| Prompt Injection Testing | plugins/ai-security-skills/plays/prompt-injection-testing.md | `prompt-injection-testing` skill | Adapted |
| Multi-Agentic System Threat Modeling | plugins/ai-security-skills/plays/multi-agentic-threat-model.md | `multi-agent-threat-model` skill | Adapted |
| AI Security Verification Standard (AISVS) | plugins/ai-security-skills/plays/ai-security-verification.md | `ai-application-security` skill | Adapted |
| LLM Risk Assessment (2025) | plugins/ai-security-skills/plays/llm-risk-assess.md | `ai-application-security` skill | Adapted |
| Agentic AI Risk Assessment | plugins/ai-security-skills/plays/agentic-ai-risk-assess.md | `multi-agent-threat-model` skill | Adapted |

## What Was NOT Copied

- Claude Code plugin components (CLAUDE.md, plugin system)
- Any executable scripts or binaries
- Datasets or example payloads
- Full repository installation

## Adapted Skills

### 1. api-security-review

Based on OWASP AISVS play and Agent Security Audit play. Covers:
- REST API security (input validation, authentication, authorization)
- Rate limiting and error handling
- Webhook security (HMAC, timestamp, replay, idempotency)
- Consent API specific checks (DPDP compliance)

### 2. prompt-injection-testing

Based on OWASP Prompt Injection Testing play (Arcanum taxonomy, CC BY 4.0). Covers:
- 18 attack techniques (ARC-T01 to T18)
- 20 evasion methods (EVA-01 to EVA-20)
- 13 attack intents (INT-01 to INT-13)
- Test execution matrix and finding template
- Defense validation checklist

### 3. multi-agent-threat-model

Based on OWASP Multi-Agentic System Threat Modeling play (CSA MAESTRO 7-layer). Covers:
- 7-layer architecture mapping applied to Aether'27
- Layer-specific threat analysis
- Cross-layer attack chain analysis
- Extended multi-agent threats (reasoning collapse, covert coordination, etc.)
- Risk prioritization matrix

### 4. ai-application-security

Based on OWASP AISVS 13-category standard and LLM Risk Assessment play. Covers:
- All 13 AISVS categories applied to Gemini privacy notice analyzer
- OWASP Top 10 for LLM Applications 2025 mapping
- AI security constraints (no PII to Gemini, human review gate)

## Security Principles from OWASP Applied

1. **OWASP Top 10 for LLM Applications 2025** — LLM01 (Prompt Injection), LLM02 (Sensitive Information Disclosure), LLM05 (Improper Output Handling), LLM06 (Excessive Agency), LLM07 (System Prompt Leakage), LLM09 (Misinformation)
2. **OWASP Top 10 for Agentic Applications 2026** — Excessive agency, tool injection, data exfiltration
3. **CSA MAESTRO 7-Layer Framework** — Multi-agent threat modeling
4. **OWASP ASVS** — Application security verification standard

## References

- OWASP Secure Agent Playbook: https://github.com/OWASP/secure-agent-playbook
- OWASP AI Security Verification Standard (AISVS)
- OWASP Top 10 for LLM Applications 2025
- OWASP Top 10 for Agentic Applications 2026
- Arcanum Prompt Injection Taxonomy (CC BY 4.0): https://github.com/Arcanum-Sec/arc_pi_taxonomy
- CSA MAESTRO Framework
