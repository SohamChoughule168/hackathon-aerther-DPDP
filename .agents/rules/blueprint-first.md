---
name: blueprint-first
description: Permanent project constraint — always follow the supplied product blueprint (Citizen-First DPDP Consent Manager, Aether'27). Do not silently change original product requirements.
---

# Rule: Blueprint-First Implementation

## Constraint
Follow the supplied product blueprint: Citizen-First DPDP Consent Manager — Team Blueprint (Aether'27). Preserve its core features, four citizen-facing screens, five database tables, API endpoints, technical architecture, and three-minute demonstration workflow.

## Requirements
1. **Do not silently change original product requirements.** If a deviation is needed, document it as an Architecture Decision Record (ADR) and flag it to the product owner.
2. **Preserve the four citizen-facing screens**: My Data Footprint, Company-specific permission management, Consent history, AI privacy notice/screenshot scanner.
3. **Preserve the five database tables**: Consent, AuditEvent, DataPrincipal, DataFiduciary, ConsentReceipt.
4. **Preserve the three-minute demonstration workflow.**
5. **Preserve the three simulated fiduciary ecosystems**: Reliance (Jio/Retail), BEST (Transit/Power), Tata (Neu/Power).
6. **Preserve multilingual support**: English, Hindi, Marathi.
7. **Do not claim integration with real companies** — fiduciaries are simulators only.
8. **Do not describe the prototype as a registered Consent Manager.**

## Enforcement
- The `aether-architect` agent validates all design work against the blueprint.
- The `privacy-security-reviewer` performs read-only compliance review.
- Any deviation requires an ADR under `docs/architecture/`.
