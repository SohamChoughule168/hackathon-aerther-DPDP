# Test Strategy — Aether'27 DPDP Consent Manager

**Status:** QA design document (pre-implementation). Based on `qa-engineer` planning.

## Test Pyramid

```
        /\
       /E2E\   Playwright (critical flows only)
      /----\
     /API\  \  Playwright API + Pytest backend integration
    /------\
   /UNIT\    \  React Testing Library + Pytest unit
  /--------\
```

## Test Categories

| Category | Tool | Scope |
|----------|------|-------|
| E2E (citizen flows) | Playwright | Consent grant, withdrawal, scanner, multilingual |
| Component | Playwright + RTL | shadcn/ui components, React components |
| API | Playwright + Pytest | REST endpoints, webhook security |
| Backend integration | Pytest | Consent engine, DB migrations, webhook handlers |
| Accessibility | axe-core + Playwright | WCAG 2.2 compliance |
| Multilingual | Playwright | EN/HI/MR UI text and Gemini analyzer |

## Test Data Policy
- NO real Aadhaar, PAN, phone, or bank data in test fixtures
- Use synthetic consent IDs and internal UUIDs only
- Test webhook secrets are test-only values

## Test Plans (to be implemented by Antigravity)
- `docs/qa/playwright-test-plan.md`
- `docs/qa/pytest-test-plan.md`
- `docs/qa/fiduciary-simulator-test-plan.md`
- `docs/qa/accessibility-test-plan.md`
- `docs/qa/multilingual-test-plan.md`
- `docs/qa/test-data-policy.md`
