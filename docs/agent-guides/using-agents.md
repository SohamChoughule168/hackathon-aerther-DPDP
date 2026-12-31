# Using Specialist Agents — Guide for Antigravity

## How to Invoke Agents

OpenCode specialist agents are invoked as subagents from the primary (Build) agent:

> Use the `aether-architect` subagent to review the system architecture.
> Use the `dpdp-researcher` subagent to verify DPDP regulatory dates.
> Use the `privacy-security-reviewer` subagent to review code designs (read-only).
> Use the `frontend-engineer` subagent to design Next.js page structure.
> Use the `backend-engineer` subagent to design FastAPI routes.
> Use the `ai-document-intelligence` subagent for Gemini analyzer design.
> Use the `qa-engineer` subagent for test planning.
> Use the `admin-console-engineer` subagent for admin RBAC design.
> Use the `devops-engineer` subagent for Docker/CI/CD design.

## Agent Capabilities Summary

| Agent | Focus | Permissions |
|-------|-------|-------------|
| aether-architect | Architecture, API contracts, DB schema | Read + edit docs/architecture |
| dpdp-researcher | DPDP regulatory research | Read + edit docs/research |
| frontend-engineer | Next.js/React frontend, shared types | Read + edit apps/, packages/shared-types |
| backend-engineer | FastAPI, DB, webhooks, simulators | Read + edit services/ |
| ai-document-intelligence | Gemini privacy notice analysis | Read + edit services/api, apps/citizen-web |
| privacy-security-reviewer | Security/privacy review | READ-ONLY (no edit) |
| qa-engineer | Test strategy, Playwright, Pytest | Read + edit docs/qa, apps/, services/ |
| admin-console-engineer | Admin dashboard, RBAC | Read + edit apps/admin-web |
| devops-engineer | Docker, CI/CD, deployment | Read + edit docs/, docker-compose, Dockerfile, .github |

## How to Use Skills

Skills are loaded automatically when relevant, or explicitly:

> Use the `consent-lifecycle-engineering` skill for consent state machine design.
> Use the `data-blind-architecture` skill for data model design.
> Use the `signed-webhook-engineering` skill for webhook implementation.
> Use the `gemini-privacy-notice-analysis` skill for Gemini scanner design.
> Use the `multilingual-indian-ux` skill for i18n implementation.
> Use the `fiduciary-simulator-testing` skill for simulator testing.
> Use the `dpdp-domain-knowledge` skill for regulatory context.

## Rules — Permanent Constraints

All agents must follow rules in `.agents/rules/`:
1. blueprint-first — follow the supplied product blueprint
2. separate-apps — separate citizen and admin applications
3. data-minimization — no raw PII, data-blind processing
4. no-secrets-frontend — no secrets in frontend code
5. typed-interfaces — TypeScript + Pydantic
6. modular-architecture — modular, maintainable components
7. validate-ai-code — validate all AI-generated code
8. no-fake-claims — no false integration/deletion/registration claims
9. retention-separation — legal retention separate from consent processing

## Deliverables — Concrete Outputs Only

Agents should produce concrete deliverables (markdown specs, type definitions, schema designs, test plans), not vague recommendations. Each agent file lists its expected deliverables.

## Prototype Status
This is a hackathon prototype, NOT a registered Consent Manager. All fiduciaries are simulators.
