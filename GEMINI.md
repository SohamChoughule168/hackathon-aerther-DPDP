# AETHER '27 — Gemini Context

This workspace is the agent ecosystem preparation for the Citizen-First DPDP Consent Manager (Aether'27) hackathon project. Antigravity should use the shared skills and specialist agents prepared here when application development begins.

## Shared Skills (`.agents/skills/`)
Antigravity can discover and use these skills automatically when the workspace is opened:

**External:**
- `frontend-design` — distinctive visual design guidance
- `playwright-best-practices` — Playwright testing patterns
- `accessibility` — WCAG 2.2 accessibility auditing
- `fastapi` — official FastAPI guidance

**Custom (project-specific):**
- `dpdp-domain-knowledge` — Indian DPDP Act/Rules domain knowledge
- `consent-lifecycle-engineering` — consent grant/withdrawal/acknowledgement/retention state machine
- `data-blind-architecture` — never persist raw PII; use random internal identifiers
- `signed-webhook-engineering` — HMAC signing, replay protection, idempotency
- `gemini-privacy-notice-analysis` — Gemini multimodal privacy notice analysis
- `multilingual-indian-ux` — English/Hindi/Marathi i18n UX patterns
- `fiduciary-simulator-testing` — Reliance/BEST/Tata simulator webhook testing

## Project Rules (`.agents/rules/`)
Permanent constraints Antigravity must follow:
1. Follow the supplied product blueprint
2. Separate citizen and admin applications
3. Consistent API contracts
4. Strict data minimization (no raw Aadhaar/PAN/bank data)
5. No secrets in frontend code
6. TypeScript + Pydantic validation
7. Modular, maintainable components
8. Validate all AI-generated code
9. Tests for important business logic
10. No false real-company integration claims
11. No false real-world deletion claims
12. No registered Consent Manager claims
13. Consent withdrawal ≠ instant deletion
14. Legal retention separate from consent processing

## Specialist Agents (`.opencode/agents/`)
- `aether-architect` — architecture & planning
- `dpdp-researcher` — DPDP regulatory research
- `frontend-engineer` — Next.js/React frontend
- `backend-engineer` — FastAPI/backend
- `ai-document-intelligence` — Gemini privacy notice analysis
- `privacy-security-reviewer` — read-only security review
- `qa-engineer` — Playwright/Pytest testing
- `admin-console-engineer` — admin dashboard/RBAC
- `devops-engineer` — Docker/CI/CD/deployment

## How Antigravity Should Use These
When application development begins, Antigravity should:
1. Open this workspace — skills and rules auto-discover
2. Invoke specialist agents via `/agent` or subagent calls
3. Load relevant skills via `/<skill-name>` for specific tasks
4. Follow all rules in `.agents/rules/`
5. Build the application incrementally: architecture → backend → citizen app → admin app → simulators → tests → deploy

This is a hackathon prototype, not a registered Consent Manager.
