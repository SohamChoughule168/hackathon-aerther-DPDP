---
name: no-secrets-frontend
description: Permanent project constraint — do not expose secrets in frontend code. All API keys and secrets must be in environment variables or backend-only.
---

# Rule: No Secrets in Frontend Code

## Constraint
Frontend code (Next.js citizen app and admin web app) must never contain API keys, signing keys, database credentials, or other secrets.

## Requirements
1. **No hardcoded secrets** in `apps/citizen-web/` or `apps/admin-web/`.
2. **No Gemini API keys** in frontend — Gemini calls go through the FastAPI backend.
3. **No webhook signing keys** in frontend — webhook verification is backend-only.
4. **No database credentials** in frontend.
5. **All secrets via environment variables** (`.env.local` for dev, platform secrets for production).
6. **Frontend environment variables** must be prefixed appropriately (e.g., `NEXT_PUBLIC_` only for truly public values).
7. **`.env.example`** contains placeholder values only — no real secrets.

## Enforcement
- `privacy-security-reviewer` performs read-only scan for secrets in frontend code.
- `frontend-engineer` ensures no secrets in frontend.
- `devops-engineer` manages `.env.example` templates.
