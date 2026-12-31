---
name: separate-apps
description: Permanent project constraint — maintain separate citizen and administrator applications. Never merge them into a single codebase.
---

# Rule: Separate Citizen and Administrator Applications

## Constraint
Maintain two separate applications:
1. **Citizen-facing web application** (`apps/citizen-web/`) — Next.js, React, TypeScript, Tailwind, shadcn/ui.
2. **Administrative dashboard** (`apps/admin-web/`) — separate Next.js app with RBAC.

## Requirements
1. Citizen app and admin app are in separate directories with separate deployments.
2. No shared frontend code between citizen and admin apps (except shared types in `packages/shared-types/`).
3. Citizen app: consent management, data footprint, withdrawal, scanner.
4. Admin app: fiduciary management, audit event viewing, RBAC, exports.
5. Separate API contracts or clearly separated namespaces for citizen vs admin operations.
6. Admin access restricted by RBAC; citizens cannot access admin routes.

## Enforcement
- `frontend-engineer` and `admin-console-engineer` maintain separate app structures.
- `privacy-security-reviewer` verifies separation and admin access restrictions.
