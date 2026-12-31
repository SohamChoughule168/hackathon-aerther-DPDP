---
name: security-audit
description: Structured application security audit methodology for codebases, APIs, and services. Based on Cloudflare security-audit-skill methodology (attribution preserved; no source code copied). Use for security reviews, vulnerability research, and focused audits. Do not execute target code outside a sandbox.
---

# Security Audit

## Source Attribution

Methodology adapted from **Cloudflare security-audit-skill** (https://github.com/cloudflare/security-audit-skill). The skill directory, scripts, and executables were NOT copied — only the documented methodology was referenced to create this project-local wrapper. Original attribution and licence preserved.

**Important:** The upstream Cloudflare skill was blocked by skills.sh security audit (Snyk High risk, 3 issues). This custom skill implements the same methodology without copying upstream code or scripts.

## When to activate

Use this skill when:
- Performing a structured security review of a codebase, API, or service
- Reviewing consent engine, webhook, or fiduciary simulator code for security defects
- Conducting a focused security audit of one change (diff, branch, PR)
- Auditing agent configurations, tool definitions, or system prompts
- A user asks "audit this code for security" or "is this secure?"

## Operating modes (from Cloudflare methodology)

### Guidance mode (default)
Loading this skill does NOT authorize a full audit or file creation. Use for security questions, focused reviews, methodology, triage, or investigation of specific findings. Read-only source inspection only.

### Diff review mode
Use when reviewing one change (a diff, branch, merge request, PR, or uncommitted work). One bounded read-only pass over the change against the repository threat model. No code execution.

### Full audit mode
Use only when explicitly requested to audit or pen-test a codebase. Requires:
- Disposable container/VM for agent session and target code (Cloudflare Universal execution safety)
- No execution of target-controlled code on the host
- User approval before starting agents, sending package names to advisory databases, or fetching dependency source

## Core principles

1. **Require a boundary and result** — For every candidate, name the lower-trust principal, accepted input/action, intended control, crossed boundary, affected principal/resource, and concrete result.
2. **Bounded local evidence** — Static analysis establishes source path. Sandboxed local tests resolve behavior only when all execution controls available.
3. **Respect source visibility** — Deployment controls, proxy behavior, provider settings absent from repo: do not assume presence or absence. Use `needs_validation`.
4. **Separate priority from certainty** — Only confirmed records receive severity. `needs_validation` has no severity.
5. **Smallest effective source fix** — Identify the invariant and narrowest source change. Describe fixes; do not modify target source.

## Security constraints (this project)

- **Never run untrusted scripts** from downloaded repositories
- **Never pipe remote scripts into PowerShell**
- **Never execute target code outside a sandbox**
- **No secrets in audit output** — findings must not contain credentials, API keys, or PII
- **Read-only on target source** — audit describes fixes, does not modify code

## Finding contract

Each finding must include:
- Affected principal, resource, security outcome
- Attack path through the code
- Impact (concrete, demonstrated)
- Severity (critical/high/medium/low/informational)
- Fix recommendation (narrowest source change)
- Reproduction steps (bounded, local only)

## Severity anchors

| Severity | Definition |
|----------|------------|
| Critical | Unauthenticated actor gains code execution, full data-store access, or account takeover |
| High | Actor fully defeats explicit security control with real consequences |
| Medium | Real boundary violation with limited blast radius or uncommon preconditions |
| Low | Disclosure of non-secret internals or minimal gain |
| Informational | Confirmed minimal-impact observation |

## References

- Cloudflare security-audit-skill: https://github.com/cloudflare/security-audit-skill
- Build your own vulnerability harness: https://blog.cloudflare.com/build-your-own-vulnerability-harness
- OWASP Top 10 (2021/2024)
- OWASP ASVS
