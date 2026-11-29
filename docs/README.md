# Football Ops — knowledge base (2026-11-28)

This handoff consolidates the design discussions for the private weekly football group. It is a reviewable baseline, not an assertion that all infrastructure or features have been end-to-end tested. The existing project foundation is commit `b99e24dd4803af729a753380b74a1c4970bd1d17` (web push environment templates).

Status vocabulary:
- **Confirmed**: product/design choice agreed in discussion.
- **Proposed**: engineering contract or default recommended for review; not a new business requirement.
- **Open**: owner must resolve before the affected implementation is accepted.

| Document | Purpose |
|---|---|
| [Project context](PROJECT_CONTEXT.md) | Current objective, verified implementation and next decisions |
| [Product requirements](requirements/PRODUCT_REQUIREMENTS.md) | Scope, roles, participant behavior |
| [Business rules](requirements/BUSINESS_RULES.md) | Three booking processes, timing, matrix, invariants |
| [Architecture](architecture/ARCHITECTURE.md) | Runtime, infrastructure, trust boundaries |
| [State machines](architecture/STATE_MACHINES.md) | Lifecycle and transition requirements |
| [Database design](architecture/DATABASE_DESIGN.md) | Nine-table baseline and proposed details |
| [API contracts](architecture/API_CONTRACTS.md) | Proposed endpoint inventory and invariants |
| [Design system](design/DESIGN_SYSTEM.md) | Electric Club tokens and UI behavior |
| [Screen specifications](design/SCREEN_SPECIFICATIONS.md) | Role-specific screens and states |
| [Visual references V2](design/references/README.md) | Canonical A1, screen/state PNG + SVG, material board and visual QA |
| [Decisions](implementation/DECISIONS.md) | Confirmed, proposed and open items |
| [Supabase region migration](implementation/SUPABASE_REGION_MIGRATION.md) | Live Singapore release, verified authentication, timings and Sydney rollback procedure |
| [Navigation performance audit](implementation/navigation-audit/README.md) | Six-screen browser timings, API and database traces, runtime regions and proposed next steps |
| [M4 final acceptance](implementation/M4_ACCEPTANCE.md) | Six reviewed behaviors, confirmed defaults and isolated test results |
| [M4 operations](implementation/M4_OPERATIONS.md) | Offline provider settings, GMT schedules, recovery and activation gates |
| [M5 acceptance](implementation/M5_ACCEPTANCE.md) | Local verification and outstanding phone tests |
| [M5 operations](implementation/M5_OPERATIONS.md) | Recipient matrix, scheduler, retry recovery, device lifecycle and rollout |
| [Implementation plan](implementation/IMPLEMENTATION_PLAN.md) | Candidate vertical slices and acceptance gates |

Read the decisions register before implementing. Visual references are reconstructed mockups, not exported original screenshots, not production code, and not a pixel-perfect native Liquid Glass implementation. Sample users/dates/times are illustrative only.
