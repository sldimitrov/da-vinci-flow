# Course Administration Platform

Private internal web application for managing course administration, participant revenue, trainer contracts/fees/compliance, and company reporting.

The system is designed as an operational administration platform. It is **not** an LMS and **not** a full accounting/ERP system.

## Project status

**Current phase:** implementation preparation / repository bootstrap.

The product architecture and implementation specifications are defined in `docs/specs/01` through `docs/specs/19`. Application code has not yet been treated as the source of truth; implementation must follow those specifications.

The first implementation milestone is `M0 — Bootstrap`, defined under `docs/exec-plans/active/`.

## Business scope

The application contains three business areas connected through the central `Course` object.

### Participants & Revenue

Manages:
- participant enrollment;
- prices and discounts;
- installment plans;
- bank transactions;
- payment allocation;
- paid / outstanding / overdue balances.

### Trainers & Fees

Manages:
- trainer master data;
- trainer assignment to a course;
- civil contracts;
- insurance-status data;
- completion and acceptance;
- fee calculations;
- payouts;
- compliance preparation and annual reporting.

### Company Reporting

Manages:
- reporting periods;
- aggregation of facts from participant and trainer processes;
- reconciliation;
- accounting exports;
- control totals and traceability.

## Explicitly out of scope

Unless a later approved specification changes the scope, the application does not include:
- LMS functionality;
- attendance tracking;
- learning materials;
- homework/tasks;
- participant portal/login;
- trainer portal/login;
- full accounting ledger;
- inventory management;
- payroll system.

## Target architecture

- **Frontend:** Next.js + TypeScript
- **Backend:** Python + Django + Django REST Framework
- **Database:** PostgreSQL
- **ORM:** Django ORM
- **Migrations:** Django migrations
- **API:** REST + OpenAPI (drf-spectacular)
- **Containers:** Docker + Docker Compose
- **Reverse proxy / TLS:** Caddy
- **Private access:** WireGuard VPN
- **Application style:** modular monolith

Authoritative business logic belongs in the backend. PostgreSQL structured data is the system of record; documents are generated outputs.

## Repository structure

The planned repository structure is:

```text
course-admin/
├── AGENTS.md
├── README.md
├── .gitignore
├── .env.example
│
├── docs/
│   ├── INDEX.md
│   ├── specs/
│   └── exec-plans/
│       ├── active/
│       └── completed/
│
├── backend/          # Django + DRF (API, domain, worker, scheduler)
├── frontend/         # Next.js (generated API client in lib/api-client/)
│
├── infra/
├── templates/
└── tests/
```

This structure may be extended during implementation, but changes must remain consistent with the architecture specifications.

## Documentation

Start with:

1. `AGENTS.md` — implementation rules for Codex/AI and developers.
2. `docs/INDEX.md` — documentation map.
3. The specification(s) relevant to the task.
4. The matching active execution plan, if one exists.

### Specification set

| ID | Specification |
|---|---|
| 01 | Master Architecture & Concept |
| 02 | Domain Model |
| 03 | Process B — Trainers, Contracts, Fees & Compliance |
| 04 | Process A — Participants & Revenue |
| 05 | Process C — Company Reporting & Accounting Exports |
| 06 | Shared Application Contracts |
| 07 | Database Schema & Migrations |
| 08 | API Specification |
| 09 | Security & Privacy |
| 10 | Documents & Templates |
| 11 | Legal Rules & Calculation Engine |
| 12 | UI / UX & Screens |
| 13 | Bank Import & Reconciliation |
| 14 | Background Jobs & Scheduler |
| 15 | Test Plan & Quality Gates |
| 16 | Deployment & Docker |
| 17 | Backup, Restore & Disaster Recovery |
| 18 | Observability & Operations |
| 19 | Implementation Plan & Milestones |

Canonical Markdown versions live under `docs/specs/`.

## Source-of-truth rules

The repository follows these principles:

- specifications define intended behavior;
- PostgreSQL structured data is authoritative at runtime;
- DOCX/PDF files are generated outputs, not primary business storage;
- legal/tax/insurance values are versioned and must not be hard-coded;
- finalized financial history must be traceable and must not be silently overwritten;
- sensitive state changes require audit records;
- retryable operations must be idempotent.

If specifications conflict in a way that affects behavior, stored data, security, privacy, finance, or compliance, implementation must stop and the conflict must be resolved explicitly.

## Development workflow

Development is milestone-driven and vertical-slice oriented.

Preferred order:

1. repository/bootstrap;
2. Docker development environment;
3. Django + Next.js skeleton;
4. PostgreSQL + Django migrations;
5. authentication / authorization;
6. audit foundation;
7. Course vertical slice;
8. Trainer vertical slice;
9. TrainerAssignment vertical slice;
10. Process B;
11. Process A;
12. Process C;
13. production hardening and release.

Do not implement broad unfinished layers when a small end-to-end vertical slice can validate the architecture first.

## Local development commands

Exact executable commands are intentionally **not invented before M0 Bootstrap is implemented**.

After M0, this section must be updated with the repository's real commands for:
- starting the development stack;
- backend tests;
- frontend tests;
- linting;
- type checking;
- Django migrations;
- integration tests;
- shutdown/reset of the local environment.

Until then, follow `docs/exec-plans/active/M0_BOOTSTRAP.md`.

## Environments

The architecture defines three environments:

- **LOCAL** — developer workstation; synthetic data only.
- **STAGING** — integration/release validation; no production secrets or uncontrolled copies of real personal data.
- **PRODUCTION** — real operational data; private VPN access and production security controls.

Development and AI-assisted work must not be performed directly against the production database.

## Security and privacy

This system may contain sensitive personal, financial, contractual and compliance data.

Never commit:
- real EGN/LNCH or equivalent identifiers;
- real production secrets;
- encryption keys;
- WireGuard private keys;
- production certificates;
- production `.env` files;
- production database dumps.

Use synthetic/fake data in development and automated tests.

Production access is private-by-default through WireGuard VPN. PostgreSQL, internal API ports, SSH and administration interfaces must not be directly exposed to the public Internet.

See `docs/specs/09_SECURITY_AND_PRIVACY.md` for the complete security contract.

## Database and migrations

All schema changes use Django migrations.

Rules include:
- never edit a migration already applied to a shared environment;
- preserve referential integrity;
- test migrations;
- use expand/contract for incompatible production changes;
- use transactions and specified concurrency controls;
- keep derived data derived when defined that way by the schema specification.

See `docs/specs/07_DATABASE_SCHEMA_AND_MIGRATIONS.md`.

## API contract

The canonical API prefix is:

```text
/api/v1
```

OpenAPI is part of the application contract. Permissions and company scope are enforced server-side.

See:
- `docs/specs/06_SHARED_APPLICATION_CONTRACTS.md`
- `docs/specs/08_API_SPECIFICATION.md`

## Testing and quality

A change is not complete merely because it compiles.

Applicable work must pass the quality gates defined in `docs/specs/15_TEST_PLAN_AND_QUALITY_GATES.md`, including relevant:
- unit tests;
- integration tests;
- migration tests;
- API contract tests;
- frontend tests/type checking/linting;
- security tests;
- regression tests.

Valid tests must not be weakened or removed merely to make CI pass.

## Deployment

Production deployment is designed around Docker Compose on a private Linux server, with Caddy as reverse proxy/TLS and WireGuard for private access.

Deployment must be reproducible from source control and documented automation. Manual one-off production modifications are not an accepted deployment strategy.

See:
- `docs/specs/16_DEPLOYMENT_AND_DOCKER.md`
- `docs/specs/17_BACKUP_RESTORE_AND_DISASTER_RECOVERY.md`
- `docs/specs/18_OBSERVABILITY_AND_OPERATIONS.md`

## Working with Codex / AI agents

Codex and other implementation agents must read `AGENTS.md` before coding.

Tasks should be small and explicit, with:
- goal;
- scope;
- relevant specs;
- preconditions;
- acceptance criteria;
- required tests;
- explicit non-goals.

Agents must not invent missing business rules or silently resolve specification conflicts.

## Current next step

Create the remaining repository handoff files and convert the approved specification set to Markdown:

1. `README.md` — this file;
2. `docs/INDEX.md`;
3. `docs/specs/01...19` Markdown files;
4. `docs/exec-plans/active/M0_BOOTSTRAP.md`;
5. `.gitignore`;
6. `.env.example`;
7. initial repository directory structure.

After that, the repository is ready to be opened in Codex and the first implementation task is **M0 Bootstrap**.

## Ownership

Internal project. Distribution, production access and use of real operational data are controlled by the project owner.
