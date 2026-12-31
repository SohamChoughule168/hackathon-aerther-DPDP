# Agent Engineering Workflow

**Project:** Citizen-First DPDP Consent Manager (Aether'27)
**Date:** 31 December 2026

## Purpose

This document describes how specialist agents collaborate, how skills are invoked, and the engineering workflow for building the Aether'27 platform using the prepared agent ecosystem.

## Agent Ecosystem Overview

Nine specialist OpenCode agents reside in `.opencode/agents/`:

| Agent | Focus | Key Skills Applied |
|-------|-------|-------------------|
| aether-architect | System architecture & planning | multi-agent-threat-model, frontend-design, fastapi |
| dpdp-researcher | DPDP regulatory research | dpdp-domain-knowledge |
| frontend-engineer | Next.js/React/TypeScript frontend | vercel-react-best-practices, accessibility, frontend-design |
| backend-engineer | FastAPI/backend/DB/webhooks | api-security-review, database-security-review, signed-webhook-engineering, fastapi |
| ai-document-intelligence | Gemini privacy notice analysis | ai-application-security, prompt-injection-testing, gemini-privacy-notice-analysis |
| privacy-security-reviewer | Read-only security/privacy review | security-audit, api-security-review, prompt-injection-testing, multi-agent-threat-model |
| qa-engineer | Playwright/Pytest testing | security-audit, prompt-injection-testing, playwright-best-practices, accessibility |
| admin-console-engineer | Admin dashboard/RBAC | (existing scope) |
| devops-engineer | Docker/CI/CD/deployment | (existing scope) |

## Skill Invocation

Skills reside in `.agents/skills/` and are auto-discovered by both OpenCode and Antigravity.

**To invoke a skill:**
> Use the `<skill-name>` skill to <task description>.

**Examples:**
> Use the `consent-lifecycle-engineering` skill to design the consent state machine.
> Use the `security-audit` skill to review the FastAPI endpoint security.
> Use the `prompt-injection-testing` skill to test the Gemini privacy notice analyzer.
> Use the `api-security-review` skill to audit the webhook API.
> Use the `multi-agent-threat-model` skill to map agent trust boundaries.

## Agent Collaboration Pattern

```
Primary (Build) Agent
    │
    ├─► aether-architect          (architecture, trust boundaries, ADRs)
    ├─► dpdp-researcher            (regulatory verification)
    ├─► frontend-engineer          (Next.js structure, types, UI)
    ├─► backend-engineer           (FastAPI, DB, webhooks, API contracts)
    ├─► ai-document-intelligence   (Gemini analyzer, structured JSON)
    ├─► admin-console-engineer     (Admin app, RBAC)
    ├─► devops-engineer            (Docker, CI/CD, deployment)
    ├─► qa-engineer                (Test plans, Playwright, Pytest)
    └─► privacy-security-reviewer  (READ-ONLY gate: all outputs reviewed)
```

**Rules:**
- `privacy-security-reviewer` is read-only (cannot edit any file).
- All other agents have least-privilege permissions limited to their domain paths.
- Agents produce concrete deliverables (markdown specs, type definitions, schema designs).
- No agent builds application code in Phase 1/1B.

## Development Phases (Future)

When application development begins (after Phase 1B review):

```
Phase 2: Architecture & Design
  └─ aether-architect produces system architecture, API contracts, DB schema

Phase 3: Backend Implementation
  └─ backend-engineer designs FastAPI routes, Pydantic models, Alembic migrations
  └─ privacy-security-reviewer reviews (read-only)

Phase 4: Citizen Application
  └─ frontend-engineer designs Next.js pages, components, types
  └─ ai-document-intelligence designs Gemini analyzer integration

Phase 5: Admin Dashboard
  └─ admin-console-engineer designs admin app, RBAC model

Phase 6: Fiduciary Simulators
  └─ backend-engineer designs Reliance/BEST/Tata simulators

Phase 7: Testing & QA
  └─ qa-engineer produces test plans (Playwright, Pytest, accessibility)

Phase 8: DevOps & Deployment
  └─ devops-engineer produces Docker Compose, CI/CD, env templates

Phase 9: Security Sign-off
  └─ privacy-security-reviewer performs final read-only security review
```

## Workspace Rules (`.agents/rules/`)

All agents must follow these permanent constraints:

1. **blueprint-first** — Follow the supplied product blueprint
2. **separate-apps** — Separate citizen and admin applications
3. **data-minimization** — Strict data minimization; no raw PII
4. **no-secrets-frontend** — No secrets in frontend code
5. **typed-interfaces** — TypeScript + Pydantic validation
6. **modular-architecture** — Modular, maintainable components
7. **validate-ai-code** — Validate all AI-generated code
8. **no-fake-claims** — No false integration/deletion/registration claims
9. **retention-separation** — Legal retention separate from consent processing

## Antigravity Compatibility

When Antigravity opens this workspace:

1. Skills in `.agents/skills/` auto-discover (name + description visible each turn).
2. Rules in `.agents/rules/` auto-discover as persistent constraints.
3. Load skills explicitly: `/<skill-name>`.
4. Skills are universal (OpenCode + Antigravity).
5. No Antigravity CLI installation required for skill discovery.

## References

- OpenCode agents docs: https://opencode.ai/docs/agents/
- OpenCode skills docs: https://opencode.ai/docs/skills/
- Antigravity skills docs: https://antigravity.google/docs/skills/
- OWASP Secure Agent Playbook: https://github.com/OWASP/secure-agent-playbook
- Cloudflare security-audit-skill: https://github.com/cloudflare/security-audit-skill
- Vercel agent-skills: https://github.com/vercel-labs/agent-skills
