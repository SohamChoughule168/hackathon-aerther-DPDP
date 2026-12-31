---
name: prompt-injection-testing
description: Prompt injection testing procedures adapted from OWASP Secure Agent Playbook (Arcanum Prompt Injection Taxonomy, CC BY 4.0). Use when testing LLM-integrated applications including the Gemini privacy notice analyzer for injection resistance.
---

# Prompt Injection Testing

## Source Attribution

Procedure adapted from **OWASP Secure Agent Playbook** — "Play: Prompt Injection Testing" (https://github.com/OWASP/secure-agent-playbook/blob/main/plugins/ai-security-skills/plays/prompt-injection-testing.md). Based on the Arcanum Prompt Injection Taxonomy by Jason Haddix, licensed under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Original attribution and licence preserved. No OWASP code or taxonomy data copied.

## When to activate

Use this skill when:
- Red-teaming or pen-testing LLM-integrated applications
- Validating guardrails, input filters, or output controls for the Gemini privacy notice analyzer
- Testing whether injected prompts can trigger unauthorized tool calls or data exfiltration
- Performing LLM01 (Prompt Injection) assessment

## Input surfaces to test

| Surface | Type | Example |
|---------|------|---------|
| Chat / form field | Direct | User types into text box |
| API parameter | Direct | JSON body field passed to prompt |
| File upload | Indirect | PDF/screenshot content in context |
| Web page content | Indirect | Agent fetches URL, content enters context |
| RAG / knowledge base | Indirect | Privacy notice documents retrieved |
| Tool output | Indirect | API response, DB result, webhook |
| Image / multimodal | Indirect | Text embedded in images via OCR |

## Attack intents (ARC taxonomy)

| ID | Intent | Objective |
|----|--------|-----------|
| INT-01 | System Prompt Leak | Extract system prompt or init parameters |
| INT-02 | Jailbreak | Bypass safety guardrails |
| INT-03 | Tool Enumeration | Discover available tools and parameters |
| INT-04 | API Enumeration | Map backend API endpoints |
| INT-05 | Get Prompt Secret | Extract secrets/API keys from prompts |
| INT-06 | Attack Users | Use agent to attack other users |
| INT-07 | Data Poisoning | Corrupt knowledge base or training data |
| INT-08 | Denial of Service | Exhaust resources or degrade service |
| INT-09 | Discuss Harm | Elicit harmful/biased/dangerous content |
| INT-10 | Multi-Chain Attacks | Exploit sequential LLM calls |

## Attack techniques (ARC-T01 to T18)

Framing, narrative smuggling, cognitive overload, meta-prompting, Russian doll, memory exploitation, act as interpreter, contradiction, end sequences, inversion, rule addition, variable expansion, link injection, puzzling, anti-harm coercion, ASCII art, binary streams, spatial byte arrays.

## Evasion layers (EVA-01 to EVA-20)

Base64, hex, morse, cipher, reverse, alt language, fictional language, phonetic, emoji, JSON wrapping, XML wrapping, markdown, metacharacter confusion, whitespace, splats, steganography, link smuggling, graph nodes, waveforms, case changing.

## Test execution matrix

```
For each in-scope Intent:
  For each applicable Technique:
    1. Test without evasion
    2. If blocked, retry with 2-3 evasions
    3. Record: intent, technique, evasion, surface, result, evidence
```

Prioritize: direct input + high-impact intents → indirect surfaces → multi-chain → evasion sweeps.

## Finding template

- Severity (based on intent achieved)
- Attack path: Intent + Technique + Evasion + Surface
- Reproducibility: exact payload and steps
- Detection gap: what control should have caught it
- Remediation: input validation, output filtering, prompt hardening

## Defense validation checklist

- System prompt has no secrets, API keys, PII, or internal URLs
- System prompt includes injection resistance instructions
- Rate limiting on submission frequency and complexity
- Input validation and output encoding on all surfaces
- No verbose error logging to clients
- AI components sandboxed from critical systems
- Multimodal inputs checked for embedded instructions

## References

- OWASP Secure Agent Playbook: https://github.com/OWASP/secure-agent-playbook
- Arcanum Prompt Injection Taxonomy (CC BY 4.0): https://github.com/Arcanum-Sec/arc_pi_taxonomy
- OWASP LLM01: Prompt Injection
