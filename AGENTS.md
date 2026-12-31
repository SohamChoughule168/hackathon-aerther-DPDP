# AETHER '27 — Citizen-First DPDP Consent Manager

## Project Purpose
A citizen-first, data-blind privacy management platform for Indian citizens to monitor personal data processing, manage optional consent permissions, and initiate verifiable consent withdrawals across multiple data fiduciaries.

This is a **hackathon prototype**, not a registered Consent Manager. All fiduciary integrations (Reliance, BEST, Tata) are **simulators only**.

## Components
1. Citizen-facing Next.js web application (`apps/citizen-web/`)
2. FastAPI backend and consent management engine (`services/api/`)
3. Separate administrative dashboard (`apps/admin-web/`)
4. Enterprise fiduciary webhook simulators (`services/fiduciary-simulator/`)
5. Gemini-powered AI privacy notice and screenshot analyzer

## Simulated Organizations
- Reliance — Jio / Retail
- BEST — Transit / Power
- Tata — Neu / Power

## Agent Ecosystem
Project-local OpenCode agents live in `.opencode/agents/`:
- `aether-architect` — system architecture & planning
- `dpdp-researcher` — DPDP Act/Rules regulatory research
- `frontend-engineer` — Next.js / React / TypeScript frontend
- `backend-engineer` — FastAPI / consent engine / database
- `ai-document-intelligence` — Gemini multimodal privacy notice analysis
- `privacy-security-reviewer` — read-only privacy & security review
- `qa-engineer` — Playwright / Pytest testing
- `admin-console-engineer` — admin dashboard & RBAC
- `devops-engineer` — Docker / CI/CD / deployment

## Skills
Project-local skills live in `.agents/skills/` and are shared between OpenCode and Antigravity:

**External (installed):**
- `frontend-design` (anthropics/skills)
- `playwright-best-practices` (currents-dev)
- `accessibility` (addyosmani/web-quality-skills)
- `fastapi` (fastapi/fastapi)
- `shadcn` — SKIPPED (blocked by skills.sh security audit: gptMalware critical finding)

**Custom (created):**
- `dpdp-domain-knowledge`
- `consent-lifecycle-engineering`
- `data-blind-architecture`
- `signed-webhook-engineering`
- `gemini-privacy-notice-analysis`
- `multilingual-indian-ux`
- `fiduciary-simulator-testing`

## Rules
Permanent project constraints in `.agents/rules/`:
- `blueprint-first` — follow the supplied product blueprint
- `separate-apps` — separate citizen and admin applications
- `data-minimization` — strict data minimization, no raw PII
- `no-secrets-frontend` — no secrets in frontend code
- `typed-interfaces` — TypeScript + Pydantic validation
- `modular-architecture` — modular, maintainable components
- `validate-ai-code` — validate all AI-generated code
- `no-fake-claims` — no false integration/deletion/registration claims
- `retention-separation` — legal retention separate from consent processing

## How to Use
Start OpenCode from this project directory:

```powershell
.\Start-OpenCode-Aether.ps1
```

Then invoke specialist agents, e.g.:
> Use the `aether-architect` subagent to review the system architecture.

Or load skills:
> Use the `consent-lifecycle-engineering` skill to design the consent state machine.

## Regulatory Status
- DPDP Act, 2023; DPDP Rules, 2025; Rule 4 (commencement Nov 13, 2026 — verify)
- Other key provisions (commencement May 13, 2027 — verify)
- This prototype is NOT a registered Consent Manager
- See `docs/research/` for sourced regulatory notes

## Stack
Frontend: Next.js, React, TypeScript, Tailwind CSS, shadcn/ui, React Flow/XYFlow
Backend: Python, FastAPI, Pydantic, SQLAlchemy, PostgreSQL, Alembic
AI: Google Gemini API (multimodal, structured JSON extraction)
Testing: Playwright, Pytest, React Testing Library
Infra: Docker, Docker Compose, GitHub, Vercel

## Important
Do not build the actual application in this workspace preparation phase. This workspace prepares the agent ecosystem, skills, rules, and documentation for Antigravity to use when application development begins.
