---
name: modular-architecture
description: Permanent project constraint — build modular and maintainable components with clear module boundaries.
---

# Rule: Modular and Maintainable Architecture

## Constraint
Build the system as separate, modular components with clear boundaries and minimal coupling.

## Requirements
1. **Separate concerns**: citizen app, admin app, backend API, fiduciary simulators, shared types.
2. **Module boundaries** are explicit — no circular dependencies.
3. **Shared code** lives in `packages/shared-types/` only.
4. **Components** are small, focused, and reusable (shadcn/ui primitives).
5. **Backend** organized by domain (consent, audit, fiduciary, webhooks).
6. **Configuration** separated from code (environment variables).
7. **Documentation** alongside code in `docs/`.

## Enforcement
- `aether-architect` defines and reviews module boundaries.
- All engineering agents follow modular patterns.
