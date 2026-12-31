# AETHER '27 Documentation Index

This directory contains the complete architecture, product, security, legal research, demo, and roadmap documentation for the Citizen-First DPDP Consent Manager prototype.

> **Prototype notice:** This is an Aether '27 hackathon reference implementation, not a registered Consent Manager under India's DPDP Rules, 2025. Reliance, BEST, and Tata integrations are simulated only.

---

## Navigation

### Architecture
| Document | Description |
|----------|-------------|
| [architecture/system-architecture.md](./architecture/system-architecture.md) | Full system architecture, module boundaries, and security boundaries. |
| [architecture/SYSTEM_CONTEXT.md](./architecture/SYSTEM_CONTEXT.md) | System context diagram, actors, and explicit trust boundaries (TB-1 to TB-5). |
| [architecture/COMPONENT_DESIGN.md](./architecture/COMPONENT_DESIGN.md) | Component-level design for each service. |
| [architecture/consent-lifecycle.md](./architecture/consent-lifecycle.md) | Five-axis consent state machine and transition rules. |
| [architecture/ERD.md](./architecture/ERD.md) | Entity-relationship diagram, five core tables, seven Phase 2 extension tables, and isolated simulator schema. |
| [architecture/database-schema.md](./architecture/database-schema.md) | Database schema, Alembic migrations, and append-only audit enforcement. |
| [architecture/webhook-spec.md](./architecture/webhook-spec.md) | Directional `kid` HMAC-SHA-256 webhook signing and replay protection. |
| [architecture/gemini-integration.md](./architecture/gemini-integration.md) | Fail-closed AI document intelligence integration. |
| [architecture/api-contracts.md](./architecture/api-contracts.md) | API contract overview. |
| [architecture/DECISION_LOG.md](./architecture/DECISION_LOG.md) | Architecture decision records (ADRs). |
| [architecture/DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md](./architecture/DATA_FLOW_AND_SEQUENCE_DIAGRAMS.md) | Data flow and sequence diagrams. |
| [architecture/AGENT_ENGINEERING_WORKFLOW.md](./architecture/AGENT_ENGINEERING_WORKFLOW.md) | Agent engineering workflow guidance. |

### API
| Document | Description |
|----------|-------------|
| [api/API_CONTRACTS.md](./api/API_CONTRACTS.md) | Detailed REST API contracts. |
| [api/openapi.yaml](./api/openapi.yaml) | OpenAPI 3.1 specification (28 paths, 34 schemas, 47 $refs verified). |

### Product
| Document | Description |
|----------|-------------|
| [product/PRODUCT_REQUIREMENTS.md](./product/PRODUCT_REQUIREMENTS.md) | Product requirements document. |
| [product/SCREEN_SPECIFICATIONS.md](./product/SCREEN_SPECIFICATIONS.md) | Screen specifications for the four citizen MVP screens. |
| [product/USER_JOURNEYS.md](./product/USER_JOURNEYS.md) | Citizen and operator user journeys. |
| [product/ACCEPTANCE_CRITERIA.md](./product/ACCEPTANCE_CRITERIA.md) | Acceptance criteria and readiness gates. |

### Data
| Document | Description |
|----------|-------------|
| [data/DATA_DICTIONARY.md](./data/DATA_DICTIONARY.md) | Canonical data dictionary and field definitions. |

### Demo
| Document | Description |
|----------|-------------|
| [demo/THREE_MINUTE_DEMO_STORYBOARD.md](./demo/THREE_MINUTE_DEMO_STORYBOARD.md) | Three-minute demo storyboard for hackathon presentation. |

### QA
| Document | Description |
|----------|-------------|
| [qa/test-strategy.md](./qa/test-strategy.md) | Test strategy covering backend, frontend, E2E, and accessibility. |

### Research (DPDP legal & regulatory)
| Document | Description |
|----------|-------------|
| [research/DPDP_LEGAL_RESEARCH.md](./research/DPDP_LEGAL_RESEARCH.md) | Consolidated DPDP Act 2023 / Rules 2025 legal research. |
| [research/dpdp-act-summary.md](./research/dpdp-act-summary.md) | DPDP Act, 2023 summary. |
| [research/dpdp-rules-2025.md](./research/dpdp-rules-2025.md) | DPDP Rules, 2025 summary. |
| [research/commencement-dates.md](./research/commencement-dates.md) | Rule 4 and key provision commencement dates (to verify). |
| [research/consent-manager-registration.md](./research/consent-manager-registration.md) | Consent Manager registration status notes. |
| [research/data-blind-processing.md](./research/data-blind-processing.md) | Data-blind architecture processing notes. |
| [research/regulatory-implementation-notes.md](./research/regulatory-implementation-notes.md) | Regulatory implementation mapping. |
| [research/retention-and-withdrawal.md](./research/retention-and-withdrawal.md) | Section 6 withdrawal vs Section 7(a) cessation analysis. |
| [research/sources.md](./research/sources.md) | Sourced regulatory references. |

### Roadmap
| Document | Description |
|----------|-------------|
| [roadmap/IMPLEMENTATION_ROADMAP.md](./roadmap/IMPLEMENTATION_ROADMAP.md) | Implementation roadmap and future work. |

### Security
| Document | Description |
|----------|-------------|
| [security/SECURITY_CONTROLS.md](./security/SECURITY_CONTROLS.md) | Implemented security controls. |
| [security/THREAT_MODEL.md](./security/THREAT_MODEL.md) | Threat model (OWASP Secure Agent Playbook / CSA MAESTRO). |
| [security/threat-model.md](./security/threat-model.md) | Consolidated threat-model review. |
| [security/PRIVACY_DATA_MAP.md](./security/PRIVACY_DATA_MAP.md) | Privacy data map and data-flow classification. |
| [security/data-minimization-review.md](./security/data-minimization-review.md) | Data-minimization review. |
| [security/privacy-by-design-review.md](./security/privacy-by-design-review.md) | Privacy-by-design review. |
| [security/OWASP_SECURITY_PLAYBOOK.md](./security/OWASP_SECURITY_PLAYBOOK.md) | OWASP security playbook mapping. |
| [security/owasp-security-review.md](./security/owasp-security-review.md) | OWASP security review. |
| [security/skill-security-review.md](./security/skill-security-review.md) | Skill-based security review notes. |

### AI
| Document | Description |
|----------|-------------|
| [ai/AI_DOCUMENT_INTELLIGENCE_SPEC.md](./ai/AI_DOCUMENT_INTELLIGENCE_SPEC.md) | AI document intelligence / privacy notice scanner specification. |

### Agent guides
| Document | Description |
|----------|-------------|
| [agent-guides/using-agents.md](./agent-guides/using-agents.md) | How to use the project-local OpenCode agents. |
| [agent-guides/antigravity-compatibility.md](./agent-guides/antigravity-compatibility.md) | Antigravity compatibility notes. |
| [agent-guides/GITHUB_SKILLS_INTEGRATION.md](./agent-guides/GITHUB_SKILLS_INTEGRATION.md) | GitHub skills integration guide. |
| [agent-guides/PHASE_1B_COMPLETION_REPORT.md](./agent-guides/PHASE_1B_COMPLETION_REPORT.md) | Phase 1B completion report. |
| [agent-guides/PHASE_2_COMPLETION_REPORT.md](./agent-guides/PHASE_2_COMPLETION.md) | Phase 2 completion report. |
| [agent-guides/PHASE_2_READINESS.md](./agent-guides/PHASE_2_READINESS.md) | Phase 2 readiness gate report. |
| [agent-guides/WORKSPACE_SETUP_REPORT.md](./agent-guides/WORKSPACE_SETUP_REPORT.md) | Workspace setup report. |

### Blueprint
| Document | Description |
|----------|-------------|
| [blueprint/Citizen-First DPDP Consent Manager – Team Blueprint (Aether' 27).pdf](./blueprint/Citizen-First%20DPDP%20Consent%20Manager%20%E2%80%93%20Team%20Blueprint%20(Aether'%2027).pdf) | Original team blueprint PDF. |

---

## How to use this documentation

Start with [system-architecture.md](./architecture/system-architecture.md) and [SYSTEM_CONTEXT.md](./architecture/SYSTEM_CONTEXT.md) for the architectural overview. Read [consent-lifecycle.md](./architecture/consent-lifecycle.md) and [ERD.md](./architecture/ERD.md) for the data model. Consult [webhook-spec.md](./architecture/webhook-spec.md) and [SECURITY_CONTROLS.md](./security/SECURITY_CONTROLS.md) for security mechanics. See [DPDP_LEGAL_RESEARCH.md](./research/DPDP_LEGAL_RESEARCH.md) for regulatory context.

## Test verification summary

See the root [`README.md`](../README.md) Testing section for actual verified results:
- Backend Pytest: 15 passed
- Citizen production build: passed
- Admin production build: passed
- OpenAPI semantic validation: passed (28 paths, 34 schemas)
- Playwright E2E: 2 passed
- Axe-core accessibility: passed
