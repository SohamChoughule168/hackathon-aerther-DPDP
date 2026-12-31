---
name: multi-agent-threat-model
description: Multi-agentic system threat modeling adapted from OWASP Secure Agent Playbook (CSA MAESTRO 7-layer framework). Use when designing or reviewing agent collaboration, orchestration, and trust boundaries in the Aether'27 agent ecosystem.
---

# Multi-Agent Threat Model

## Source Attribution

Procedure adapted from **OWASP Secure Agent Playbook** — "Play: Multi-Agentic System Threat Modeling" (https://github.com/OWASP/secure-agent-playbook/blob/main/plugins/ai-security-skills/plays/multi-agentic-threat-model.md). Uses CSA MAESTRO 7-layer framework and OWASP Multi-Agentic System Threat Modeling Guide v1.0. Original OWASP attribution and licence preserved. No OWASP code copied.

## When to activate

Use this skill when:
- Designing multi-agent collaboration (architect → backend → frontend → QA → security reviewer)
- Reviewing agent orchestration and trust boundaries
- Assessing supervisor-agent, hierarchical, or distributed agent patterns
- Analyzing shared memory, tool access, or cross-agent communication
- Performing pre-deployment security review of agentic systems

## MAESTRO 7-layer mapping (applied to Aether'27)

| Layer | Aether'27 Components | Security Focus |
|-------|---------------------|----------------|
| L7: Agent Ecosystem | Citizen app, admin app, fiduciary simulators | Agent impersonation, integration vulnerabilities |
| L6: Security & Compliance | privacy-security-reviewer, RBAC, audit events | Security reviewer integrity, compliance |
| L5: Evaluation & Observability | QA engineer, test plans, audit logging | Monitoring integrity, detection evasion |
| L4: Deployment & Infrastructure | Docker, Docker Compose, PostgreSQL, Vercel | Container security, orchestration |
| L3: Agent Frameworks | OpenCode subagents, skills, AGENTS.md | Framework security, supply chain |
| L2: Data Operations | PostgreSQL (5 tables), shared types, audit log | Data poisoning, memory isolation, RAG |
| L1: Foundation Models | Gemini API, multimodal analysis | Prompt injection, adversarial examples |

## Threat assessment procedure

1. **Map architecture** to MAESTRO 7 layers
2. **Identify layer-specific threats** using the play's checklists
3. **Analyze cross-layer attack chains** (supply chain, lateral movement, data leakage cascades, goal drift)
4. **Assess architecture pattern risks** (supervisor-agent, hierarchical, distributed, human-in-the-loop)
5. **Prioritize risks** using likelihood × impact matrix
6. **Define layered mitigations** (defense in depth, zero trust, least privilege)

## Extended multi-agent threats (MAESTRO)

- Reasoning collapse across delegation chains
- Emergent covert coordination between agents
- Heterogeneous multi-agent exploits
- Goal drift in delegated chains
- Trust misuse between legitimate agents

## Output format

```
## Multi-Agent Threat Model: [System Name]

### MAESTRO 7-Layer Architecture Map
[Layer → Component → Security focus]

### Layer-Specific Threat Assessment
[Findings per layer]

### Cross-Layer Attack Chain Analysis
[Multi-layer threat scenarios]

### Risk Prioritization Matrix
| Layer | Threat | Likelihood | Impact | Priority |

### Layered Mitigation Strategy
[Defense-in-depth recommendations]
```

## References

- OWASP Secure Agent Playbook: https://github.com/OWASP/secure-agent-playbook
- CSA MAESTRO Framework
- OWASP Multi-Agentic System Threat Modeling Guide v1.0
- OWASP Top 10 for Agentic Applications 2026
