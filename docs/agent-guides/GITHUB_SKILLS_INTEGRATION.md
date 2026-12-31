# GitHub Skills Integration — Phase 1B

**Project:** Citizen-First DPDP Consent Manager (Aether'27)
**Phase:** 1B — Agent Ecosystem Expansion
**Date:** 31 December 2026

## Purpose

This document records all GitHub repositories researched, skills downloaded/installed, skills created/adapted, and the integration of new resources into the Aether'27 agent ecosystem.

## GitHub Repositories Researched

| # | Repository | Owner | Purpose | Status | Licence | Security Assessment |
|---|-----------|-------|---------|--------|---------|---------------------|
| 1 | cloudflare/security-audit-skill | Cloudflare | Multi-phase security audit methodology | SKIPPED (blocked by audit) | Not verified | Snyk High (3 issues) — blocked by skills.sh |
| 2 | OWASP/secure-agent-playbook | OWASP | AI security plays (standalone procedures) | ADAPTED (wrappers created) | OWASP licence | No executable code copied; procedures only |
| 3 | vercel-labs/agent-skills | Vercel Labs | React/Next.js best practices skill | INSTALLED | MIT | Safe (verified via skills.sh) |
| 4 | kondwani0099/antigravity-fullstack-agent-core | kondwani0099 | FastAPI+Vue reference architecture | STUDIED ONLY (no install) | Not verified | Install scripts not executed |
| 5 | 0xzahed/antigravity-skills | 0xzahed | Large Antigravity skill catalog | REVIEWED (catalog only) | Not verified | No skills downloaded from this repo |

## Skills Downloaded (External)

| # | Skill ID | Source Repository | Source Path | Commit/Version | Licence | Agents |
|---|----------|-------------------|-------------|----------------|---------|--------|
| 1 | frontend-design | anthropics/skills | skills/frontend-design | main | Not verified | OpenCode, Antigravity |
| 2 | playwright-best-practices | currents-dev/playwright-best-practices-skill | skills/playwright-best-practices | main | Not verified | OpenCode, Antigravity |
| 3 | accessibility | addyosmani/web-quality-skills | skills/accessibility | main | Not verified | OpenCode, Antigravity (Snyk Medium — review before use) |
| 4 | fastapi | fastapi/fastapi | skills/fastapi | main | Not verified | OpenCode, Antigravity |
| 5 | vercel-react-best-practices | vercel-labs/agent-skills | skills/react-best-practices | main | MIT | OpenCode, Antigravity |

**Skipped (blocked by skills.sh security audit):**
- `security-audit` from cloudflare/security-audit-skill — Snyk High risk (3 issues). Not bypassed. Not installed.

**Skipped (not applicable):**
- `shadcn` from shadcn/ui — blocked by skills.sh security audit (critical gptMalware finding). Not installed (Phase 1).

## Skills Created (Custom / Project-Specific)

| # | Skill ID | Basis | Source Attribution | Licence |
|---|----------|-------|-------------------|---------|
| 1 | security-audit | Cloudflare methodology | https://github.com/cloudflare/security-audit-skill | Internal (methodology only, no code copied) |
| 2 | api-security-review | OWASP Secure Agent Playbook | https://github.com/OWASP/secure-agent-playbook | Internal (procedures only, no code copied) |
| 3 | multi-agent-threat-model | OWASP Secure Agent Playbook | https://github.com/OWASP/secure-agent-playbook | Internal (procedures only, no code copied) |
| 4 | prompt-injection-testing | OWASP Secure Agent Playbook (Arcanum taxonomy, CC BY 4.0) | https://github.com/OWASP/secure-agent-playbook | Internal (procedures only; taxonomy CC BY 4.0) |
| 5 | database-security-review | Custom (DPDP data-blind requirements) | Internal | Internal |
| 6 | ai-application-security | OWASP Secure Agent Playbook (AISVS, LLM Top 10) | https://github.com/OWASP/secure-agent-playbook | Internal (procedures only, no code copied) |

All custom skills reside in `.agents/skills/<skill-id>/SKILL.md` with valid YAML frontmatter (`name`, `description`).

## Skills from Phase 1 (Already Existing — Not Reinstalled)

| # | Skill ID | Source |
|---|----------|--------|
| 7 | consent-lifecycle-engineering | Custom (Phase 1) |
| 8 | data-blind-architecture | Custom (Phase 1) |
| 9 | signed-webhook-engineering | Custom (Phase 1) |
| 10 | gemini-privacy-notice-analysis | Custom (Phase 1) |
| 11 | multilingual-indian-ux | Custom (Phase 1) |
| 12 | fiduciary-simulator-testing | Custom (Phase 1) |

## Rejected / Skipped Resources

| Resource | Reason |
|----------|--------|
| cloudflare/security-audit-skill (security-audit skill) | Blocked by skills.sh security audit: Snyk High risk (3 issues). Not bypassed. Custom `security-audit` skill created instead using documented methodology only. |
| shadcn/ui skill | Blocked by skills.sh security audit: critical gptMalware finding (Socket) + Medium Snyk (2 issues). |
| kondwani0099/antigravity-fullstack-agent-core | FastAPI + Vue reference (not our stack: Next.js + FastAPI). Install scripts (install.ps1, install.sh) NOT executed. Architecture studied only. |
| 0xzahed/antigravity-skills | Large catalog; no individual skills downloaded. Reviewed catalog only. No non-duplicate, high-quality skills identified that justified installation. |

## Agent-to-Skill Mappings

| Agent | Skills to Apply |
|-------|----------------|
| privacy-security-reviewer | security-audit, api-security-review, prompt-injection-testing, multi-agent-threat-model |
| frontend-engineer | vercel-react-best-practices, accessibility, frontend-design |
| backend-engineer | api-security-review, database-security-review, signed-webhook-engineering, fastapi |
| ai-document-intelligence | ai-application-security, prompt-injection-testing, gemini-privacy-notice-analysis |
| qa-engineer | security-audit (regression testing), prompt-injection-testing, playwright-best-practices, accessibility |
| aether-architect | multi-agent-threat-model, frontend-design, fastapi |
| dpdp-researcher | dpdp-domain-knowledge |
| admin-console-engineer | (none new; existing scope sufficient) |
| devops-engineer | (none new; existing scope sufficient) |

## How Antigravity Uses the Skills

When Antigravity opens this workspace:

1. Skills in `.agents/skills/` auto-discover via Antigravity's workspace skill discovery (`.agents/skills/<folder>/SKILL.md`).
2. Rules in `.agents/rules/` auto-discover as persistent project constraints.
3. Load a skill explicitly: `/<skill-name>` (e.g., `/security-audit`, `/api-security-review`, `/prompt-injection-testing`).
4. Skills are universal: available to both OpenCode and Antigravity agents.

## Manual Verification Procedure (Antigravity IDE)

Since Antigravity CLI is not installed locally:

1. Open the workspace in Antigravity IDE.
2. Open Plugins > Skills to view installed skills.
3. Verify each skill's name and description appear.
4. Type `/` in the composer to see available skills.
5. Invoke a skill: `/security-audit` or `/api-security-review`.
6. Verify SKILL.md content loads correctly.

## Security Notes

- No executable files (.ps1, .sh, .bat, .exe, .dll, .py) were copied from external repositories.
- The Cloudflare security-audit-skill scripts (advise.cjs, unit-review scripts, etc.) were NOT copied — only the documented methodology was referenced.
- No OWASP code or datasets were copied — only standalone play procedures were adapted into skill wrappers.
- All secrets must remain in environment variables; none in skill files.
- Custom skills contain no executable code — documentation only.
