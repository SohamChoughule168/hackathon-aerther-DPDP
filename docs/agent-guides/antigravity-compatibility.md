# Antigravity Compatibility Guide

## How Antigravity Discovers This Workspace

When Antigravity opens this workspace:

1. **Skills**: Antigravity scans `.agents/skills/<folder>/SKILL.md` automatically. All 11 skills are discoverable.
2. **Rules**: Antigravity scans `.agents/rules/*.md` for persistent project constraints. All 9 rules are discoverable.
3. **AGENTS.md**: Root-level `AGENTS.md` provides project context and stack info.
4. **GEMINI.md**: Root-level `GEMINI.md` provides Gemini-specific context.
5. **OpenCode agents**: `.opencode/agents/*.md` are OpenCode-specific (not Antigravity agents, but document the specialist team).

## Skill Sharing — OpenCode ↔ Antigravity

Skills installed with `npx skills add <repo> -p -a opencode -a antigravity --copy` are copied to `.agents/skills/` and are universal — available to both OpenCode and Antigravity.

| Skill | OpenCode | Antigravity |
|-------|----------|-------------|
| frontend-design | ✓ | ✓ |
| playwright-best-practices | ✓ | ✓ |
| accessibility | ✓ | ✓ |
| fastapi | ✓ | ✓ |
| dpdp-domain-knowledge | ✓ | ✓ |
| consent-lifecycle-engineering | ✓ | ✓ |
| data-blind-architecture | ✓ | ✓ |
| signed-webhook-engineering | ✓ | ✓ |
| gemini-privacy-notice-analysis | ✓ | ✓ |
| multilingual-indian-ux | ✓ | ✓ |
| fiduciary-simulator-testing | ✓ | ✓ |

## Recommended Workflow for Antigravity

1. Open the workspace in Antigravity
2. Skills auto-discover (names + descriptions visible each turn)
3. Load relevant skill for the task: `/<skill-name>`
4. Follow all rules in `.agents/rules/`
5. Build incrementally: architecture → backend → citizen app → admin app → simulators → tests → deploy

## Installation Command (for reference)

```powershell
npx skills add <repository> -p -a opencode -a antigravity --copy -s <skill-name>
```

## Notes
- Antigravity CLI is not installed locally (workspace preparation only).
- All skills are project-local (not global).
- No global OpenCode configuration was modified.
- shadcn skill was SKIPPED due to critical security audit findings (gptMalware).
