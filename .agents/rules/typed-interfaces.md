---
name: typed-interfaces
description: Permanent project constraint — use TypeScript typing in frontend and Pydantic validation in backend. No untyped interfaces.
---

# Rule: Typed Interfaces (TypeScript + Pydantic)

## Constraint
All frontend code uses TypeScript with strict typing. All backend request/response models use Pydantic v2 validation.

## Requirements
1. **Frontend**: TypeScript strict mode; no `any` types in shared types or public APIs.
2. **Backend**: Pydantic v2 models for all request/response bodies.
3. **Shared types** in `packages/shared-types/` mirrored between TypeScript and Python.
4. **API contracts** strictly typed — no untyped endpoints.
5. **Database models** use SQLAlchemy 2.0 with type annotations.
6. **Type boundaries** between citizen app, admin app, backend, and simulators are explicit.

## Enforcement
- `frontend-engineer` maintains TypeScript types.
- `backend-engineer` maintains Pydantic models.
- `aether-architect` ensures API contract consistency.
