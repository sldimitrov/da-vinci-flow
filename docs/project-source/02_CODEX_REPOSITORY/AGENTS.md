# AGENTS.md

## Mission

Build and maintain the private internal course-administration application defined by the repository specifications. The system manages participant revenue, trainer contracts/fees/compliance, and company reporting. It is **not** an LMS and **not** a full accounting/ERP system.

## Read before coding

1. Read `docs/INDEX.md`.
2. Read only the specifications relevant to the task.
3. For milestone/feature work, read the matching file in `docs/exec-plans/active/` if one exists.
4. Inspect existing code, tests, migrations and contracts before changing anything.
5. If specifications conflict in a way that affects behavior, stored data, security or finance, stop and report the conflict instead of guessing.

The specifications are the source of truth.

### Specification map

- Architecture/domain: `docs/specs/01_MASTER_ARCHITECTURE.md`, `docs/specs/02_DOMAIN_MODEL.md`
- Business processes: `docs/specs/03_PROCESS_B_TRAINERS.md`, `docs/specs/04_PROCESS_A_PARTICIPANTS.md`, `docs/specs/05_PROCESS_C_REPORTING.md`
- Shared contracts/data/API/security: `docs/specs/06_SHARED_APPLICATION_CONTRACTS.md`, `docs/specs/07_DATABASE_SCHEMA_AND_MIGRATIONS.md`, `docs/specs/08_API_SPECIFICATION.md`, `docs/specs/09_SECURITY_AND_PRIVACY.md`
- Documents/legal/UI/banking/jobs: `docs/specs/10_DOCUMENTS_AND_TEMPLATES.md`, `docs/specs/11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`, `docs/specs/12_UI_UX_AND_SCREENS.md`, `docs/specs/13_BANK_IMPORT_AND_RECONCILIATION.md`, `docs/specs/14_BACKGROUND_JOBS_AND_SCHEDULER.md`
- Quality/operations: `docs/specs/15_TEST_PLAN_AND_QUALITY_GATES.md`, `docs/specs/16_DEPLOYMENT_AND_DOCKER.md`, `docs/specs/17_BACKUP_RESTORE_AND_DISASTER_RECOVERY.md`, `docs/specs/18_OBSERVABILITY_AND_OPERATIONS.md`, `docs/specs/19_IMPLEMENTATION_PLAN_AND_MILESTONES.md`

## Target architecture

- Next.js + TypeScript frontend
- Python + FastAPI backend
- PostgreSQL + SQLAlchemy + Alembic
- Docker + Docker Compose
- Caddy reverse proxy/TLS
- WireGuard private access
- REST + OpenAPI
- Modular monolith

Do not introduce microservices, Kubernetes, Kafka, Redis or other major infrastructure without an approved architecture change.

## Product boundaries

Business areas:
- **Participants & Revenue** — enrollment, pricing, installments, bank transactions, allocations, balances.
- **Trainers & Fees** — trainer, assignment, contract, insurance-status data, acceptance, calculation, payout, compliance.
- **Company Reporting** — periods, aggregation, reconciliation, accounting exports and control totals.

`Course` is the shared central object.

Out of scope unless explicitly added: LMS, attendance, learning materials, homework, participant portal, trainer portal, full accounting ledger, inventory, payroll.

## Non-negotiable rules

1. **Data first, documents second.** PostgreSQL is authoritative; DOCX/PDF files are generated outputs.
2. **Backend owns business logic.** The frontend must not independently calculate taxes, insurance, trainer net fee, balances, compliance obligations or legal deadlines.
3. **No hard-coded legal values.** Use versioned rule sets from `11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`.
4. **Financial history is traceable.** Never silently overwrite approved calculations, payments, allocations, compliance facts or finalized documents; use defined revisions/reversals/replacements.
5. **Audit sensitive actions.** Financial approvals, payment/reconciliation changes, document finalization and permission/security changes require audit events.
6. **Retryable operations are idempotent.** Especially bank imports, document generation, background jobs and exports.

## Security and privacy

Follow `docs/specs/09_SECURITY_AND_PRIVACY.md`.

Never commit or log real personal identifiers, secrets, encryption keys, WireGuard private keys, production certificates, production `.env` files or production database dumps. Use synthetic data for development/tests. Production DB/API/SSH/admin interfaces must not be publicly exposed.

## Database and migrations

Follow `docs/specs/07_DATABASE_SCHEMA_AND_MIGRATIONS.md`.

- Every schema change requires Alembic.
- Never edit a migration already applied to a shared environment.
- Preserve referential integrity and documented constraints.
- Use transactions and specified concurrency controls.
- Do not persist redundant derived values when the spec defines them as derived.

## API

Follow `docs/specs/06_SHARED_APPLICATION_CONTRACTS.md` and `docs/specs/08_API_SPECIFICATION.md`.

- Canonical base path: `/api/v1`.
- Enforce permissions and company scope server-side.
- Use the shared error contract.
- Use idempotency/optimistic concurrency where specified.
- OpenAPI is part of the contract.
- Do not create undocumented alias endpoints.

## UI

Follow `docs/specs/12_UI_UX_AND_SCREENS.md`.

Show only allowed actions, expose blockers clearly, mask sensitive data, handle concurrency conflicts explicitly, and never duplicate authoritative calculations in TypeScript.

## Documents and calculations

Follow `docs/specs/10_DOCUMENTS_AND_TEMPLATES.md` and `docs/specs/11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`.

Templates are versioned. Generated documents retain source/template metadata. Calculations are deterministic and reproducible with their exact ruleset/input snapshot. Do not assume equal monthly trainer-fee allocation unless the active policy explicitly requires it.

## Banking and jobs

Follow `docs/specs/13_BANK_IMPORT_AND_RECONCILIATION.md` and `docs/specs/14_BACKGROUND_JOBS_AND_SCHEDULER.md`.

Bank imports require duplicate protection. Suggestions are not confirmed allocations. Reversals preserve history. Background jobs must be idempotent, retryable and recoverable using the specified PostgreSQL queue/outbox design.

## Testing and quality

Follow `docs/specs/15_TEST_PLAN_AND_QUALITY_GATES.md`.

For applicable changes, add/run unit, integration, migration, frontend and API-contract tests. Add regression tests for bug fixes. Never weaken valid tests merely to make CI pass.

Use executable commands already defined by the repository (`README.md`, package scripts, task runner or CI). Do not invent commands that do not exist.

## Deployment and operations

Follow `docs/specs/16_DEPLOYMENT_AND_DOCKER.md`, `docs/specs/17_BACKUP_RESTORE_AND_DISASTER_RECOVERY.md` and `docs/specs/18_OBSERVABILITY_AND_OPERATIONS.md`.

Production changes must be reproducible from source control and preserve backup/restore, rollback, health checks, logs/metrics and private-network exposure.

## Task workflow

Before coding:
- read `docs/INDEX.md`, relevant specs and active plan if applicable;
- inspect implementation/tests/migrations;
- identify assumptions/conflicts;
- provide a short plan for substantial changes.

During coding:
- prefer small vertical slices;
- keep domain logic out of route handlers and UI components;
- keep scope tight;
- add tests with code;
- add migrations with schema changes;
- update docs when contracts change.

After coding:
- run applicable repository-defined checks;
- report changed files and migrations;
- report commands/tests and results;
- report unresolved issues;
- do not claim completion while required checks fail.

## Nested AGENTS.md

Directories may contain more specific `AGENTS.md` files, for example `apps/api/AGENTS.md` and `apps/web/AGENTS.md`. Follow the nearest applicable file in addition to this root file. Nested instructions may specialize implementation details but may not weaken security, privacy, audit, legal-rule versioning or financial traceability requirements.

## Preferred implementation order

Unless an active plan says otherwise:

1. repository/bootstrap
2. Docker development environment
3. FastAPI + Next.js skeleton
4. PostgreSQL + Alembic
5. authentication/authorization
6. audit foundation
7. Course vertical slice
8. Trainer vertical slice
9. TrainerAssignment vertical slice
10. Process B
11. Process A
12. Process C
13. operational hardening / production release

## AI / Codex behavior

Do not invent missing business rules, broaden scope without approval, refactor unrelated working code, bypass domain validation, move authoritative calculations to the frontend, hard-code current legal values, expose sensitive data, skip migrations, silently resolve specification conflicts, or claim success before required checks pass.

When blocked, report: what is ambiguous, which specs are involved, the possible choices, and the decision required.

## Definition of Done

A feature is complete only when all applicable conditions are met: spec-compliant implementation; server-side permissions; validation/error behavior; required audit; migrations for schema changes; tests added and passing; correct API/OpenAPI contract; compliant sensitive-data handling; docs updated for contract changes; no hidden blocker; applicable CI/quality gates pass.
