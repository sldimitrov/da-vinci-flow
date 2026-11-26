# Project Documentation Index

## Purpose

This file is the primary navigation map for the project documentation.

Use it to identify:
- which specification governs a task;
- which document is authoritative for a given topic;
- which supporting specifications must be read together;
- which execution plan applies to the current implementation milestone.

For repository-wide working rules, read the root `AGENTS.md` first.

---

## Folder layout

| Path | Contents | Edited? |
|---|---|---|
| `docs/README.md` | This index | Yes |
| `docs/PROJECT_OVERVIEW.md` | Short project summary in Bulgarian | Yes |
| `docs/specs/` | Specifications 01–19 (Bulgarian) and their images in `specs/assets/` | Yes, the **single source of truth** |
| `docs/adr/` | Architecture decision records | New ADRs are added; accepted ones are not rewritten |
| `docs/exec-plans/` | Milestone execution plans (`active/`, `completed/`) | Yes |
| `docs/guides/` | How we write code: conventions and style guides | Yes |
| `docs/deployment/` | How to install and run the application on a server (`SERVER_SETUP.md`) | Yes |
| `docs/meetings/` | Decisions from team meetings, with links to the ADRs/specs they changed | Yes (new file per meeting) |
| `docs/use-cases/` | Use cases (Bulgarian) with Mermaid diagrams, open questions and validation checklists, following the user flow | Yes |
| `docs/documents/` | Blank document forms the system must produce (contract, declarations, НАП forms), mapped to process steps in its README | **No** for the forms (reference copies); README yes |
| `docs/reference/` | Business reference material, e.g. the course checklist | Yes |
| `docs/archive/word-v0.1/` | Original Word files of specs 01–19 and the checklist | **No.** Frozen snapshot; see its README |

Change a specification by editing its Markdown file in a pull request, together with the code that implements the change where possible.

---

## Documentation hierarchy

### 1. Project foundation

These documents define the product, architecture and domain model.

| ID | Document | Purpose |
|---|---|---|
| 01 | `docs/specs/01_MASTER_ARCHITECTURE.md` | Product concept, scope, system boundaries, roles, high-level architecture and deployment model |
| 02 | `docs/specs/02_DOMAIN_MODEL.md` | Domain entities, relationships, invariants and ownership of business data |

### 2. Business processes

These documents define the three core business processes.

| ID | Document | Purpose |
|---|---|---|
| 03 | `docs/specs/03_PROCESS_B_TRAINERS.md` | Trainers, contracts, insurance-status data, acceptance, fee calculation, payout and compliance |
| 04 | `docs/specs/04_PROCESS_A_PARTICIPANTS.md` | Participants, enrollment, prices, installments, bank payments, allocations and balances |
| 05 | `docs/specs/05_PROCESS_C_REPORTING.md` | Company reporting, reconciliation, reporting periods and accounting exports |

### 3. Shared application contracts

These specifications apply across all business processes.

| ID | Document | Purpose |
|---|---|---|
| 06 | `docs/specs/06_SHARED_APPLICATION_CONTRACTS.md` | Shared application rules: auth, RBAC, errors, idempotency, concurrency, jobs and API conventions |
| 07 | `docs/specs/07_DATABASE_SCHEMA_AND_MIGRATIONS.md` | PostgreSQL schema, constraints, indexes, views, migrations and DB evolution rules |
| 08 | `docs/specs/08_API_SPECIFICATION.md` | Canonical REST API endpoints, request/response contracts, permissions and status codes |
| 09 | `docs/specs/09_SECURITY_AND_PRIVACY.md` | Security, privacy, PII handling, VPN access, encryption, secrets and audit controls |

### 4. Supporting systems

These documents define reusable subsystems used by the business processes.

| ID | Document | Purpose |
|---|---|---|
| 10 | `docs/specs/10_DOCUMENTS_AND_TEMPLATES.md` | Document templates, generation, versioning, storage, PDF/DOCX lifecycle and official export formats |
| 11 | `docs/specs/11_LEGAL_RULES_AND_CALCULATION_ENGINE.md` | Versioned legal rules, deterministic calculation engine, rounding and reproducibility |
| 12 | `docs/specs/12_UI_UX_AND_SCREENS.md` | Navigation, screens, forms, workspace patterns, states and frontend behavior |
| 13 | `docs/specs/13_BANK_IMPORT_AND_RECONCILIATION.md` | Bank import, normalization, duplicate detection, matching, allocation and reconciliation |
| 14 | `docs/specs/14_BACKGROUND_JOBS_AND_SCHEDULER.md` | Background jobs, scheduler, outbox, retries, leases, recovery and async processing |

### 5. Quality, deployment and operations

These documents govern how the system is tested, deployed, recovered and operated.

| ID | Document | Purpose |
|---|---|---|
| 15 | `docs/specs/15_TEST_PLAN_AND_QUALITY_GATES.md` | Test strategy, coverage, CI gates, release gates and Definition of Done |
| 16 | `docs/specs/16_DEPLOYMENT_AND_DOCKER.md` | Docker architecture, environments, Caddy, CI/CD and production deployment |
| 17 | `docs/specs/17_BACKUP_RESTORE_AND_DISASTER_RECOVERY.md` | Backups, retention, restore procedures, RPO/RTO and disaster recovery |
| 18 | `docs/specs/18_OBSERVABILITY_AND_OPERATIONS.md` | Logging, metrics, dashboards, alerting, incidents and operational runbooks |
| 19 | `docs/specs/19_IMPLEMENTATION_PLAN_AND_MILESTONES.md` | Implementation sequence, milestones, vertical slices, quality gates and delivery plan |

---

## Execution plans

Implementation work is driven by execution plans under:

- `docs/exec-plans/active/`
- `docs/exec-plans/completed/`

For milestone or feature work:
1. read the relevant specification(s);
2. read the active execution plan, if one exists;
3. implement only the scope defined by the plan;
4. move the plan to `completed/` only after its exit criteria are satisfied.

The initial execution plan is expected to be:

`docs/exec-plans/active/M0_BOOTSTRAP.md`

---

## Architecture decision records

Decisions that change a specification baseline are recorded under `docs/adr/`. Where an ADR and a v0.1 specification disagree, the ADR wins until the specification is revised.

| ID | Document | Purpose |
|---|---|---|
| ADR-0001 | `docs/adr/0001-django-backend-stack.md` | Django + DRF replaces FastAPI + SQLAlchemy + Alembic; `backend/` and `frontend/` replace `apps/api` and `apps/web` |
| ADR-0002 | `docs/adr/0002-trainer-fee-and-contract-after-course.md` | The trainer's fee (50% of the money received) and the civil contract come after the course; new assignment order |
| ADR-0003 | `docs/adr/0003-legal-rule-sets-and-net-fee.md` | Versioned legal rule sets (edited on "Правни правила", activated by the accountant) and the net fee calculation — MVP of spec 11 |
| ADR-0004 | `docs/adr/0004-manual-payout-and-reporting.md` | Paid and reported are marked by hand; no payout objects or bank reconciliation (MVP of spec 03 §10–11) |
| ADR-0005 | `docs/adr/0005-production-admin-access.md` | Django admin can be switched on for the server (`DJANGO_ADMIN_ENABLED`), reachable only through an SSH tunnel (proposed) |

---

## Coding guides

Guides describe how code is written. They never change behavior defined by the specifications or ADRs.

| Guide | Purpose |
|---|---|
| `docs/guides/django-styleguide.md` | Backend style based on the HackSoft Django Styleguide: what we adopt, naming, layers, tests and our deliberate deviations. Short agent version: `backend/AGENTS.md` |

---

## Which documents to read for common tasks

### Repository / infrastructure bootstrap
Read:
- `01_MASTER_ARCHITECTURE.md`
- `06_SHARED_APPLICATION_CONTRACTS.md`
- `09_SECURITY_AND_PRIVACY.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`
- `16_DEPLOYMENT_AND_DOCKER.md`
- `18_OBSERVABILITY_AND_OPERATIONS.md`
- `19_IMPLEMENTATION_PLAN_AND_MILESTONES.md`

### Course feature
Read:
- `01_MASTER_ARCHITECTURE.md`
- `02_DOMAIN_MODEL.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `12_UI_UX_AND_SCREENS.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`

### Trainer feature
Read:
- `02_DOMAIN_MODEL.md`
- `03_PROCESS_B_TRAINERS.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `09_SECURITY_AND_PRIVACY.md`
- `10_DOCUMENTS_AND_TEMPLATES.md`
- `11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`
- `12_UI_UX_AND_SCREENS.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`

### Participant / enrollment / payment feature
Read:
- `02_DOMAIN_MODEL.md`
- `04_PROCESS_A_PARTICIPANTS.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `12_UI_UX_AND_SCREENS.md`
- `13_BANK_IMPORT_AND_RECONCILIATION.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`

### Reporting / accounting export feature
Read:
- `05_PROCESS_C_REPORTING.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `10_DOCUMENTS_AND_TEMPLATES.md`
- `11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`

### Legal-rule or fee calculation change
Read:
- `03_PROCESS_B_TRAINERS.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `09_SECURITY_AND_PRIVACY.md`
- `11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`

### Bank import / reconciliation change
Read:
- `04_PROCESS_A_PARTICIPANTS.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `09_SECURITY_AND_PRIVACY.md`
- `13_BANK_IMPORT_AND_RECONCILIATION.md`
- `14_BACKGROUND_JOBS_AND_SCHEDULER.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`

### Background processing
Read:
- `06_SHARED_APPLICATION_CONTRACTS.md`
- `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `08_API_SPECIFICATION.md`
- `14_BACKGROUND_JOBS_AND_SCHEDULER.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`
- `18_OBSERVABILITY_AND_OPERATIONS.md`

### Deployment / production operations
Read:
- `09_SECURITY_AND_PRIVACY.md`
- `15_TEST_PLAN_AND_QUALITY_GATES.md`
- `16_DEPLOYMENT_AND_DOCKER.md`
- `17_BACKUP_RESTORE_AND_DISASTER_RECOVERY.md`
- `18_OBSERVABILITY_AND_OPERATIONS.md`

---

## Precedence and conflict handling

The documentation is intended to be consistent, but later documents may refine earlier ones.

When two documents appear to conflict:

1. Do not silently invent a compromise.
2. Prefer a more specific rule over a general one when both can coexist.
3. Prefer a later specification only when it clearly and intentionally refines an earlier rule.
4. Never weaken:
   - security/privacy;
   - auditability;
   - legal-rule versioning;
   - financial traceability;
   - migration safety;
   - backup/restore requirements.
5. If the conflict changes stored data, API behavior, calculations or financial state, report the conflict before implementation.

---

## Source-of-truth rules

- **Business concepts and relationships:** `02_DOMAIN_MODEL.md`
- **Trainer workflow:** `03_PROCESS_B_TRAINERS.md`
- **Participant/payment workflow:** `04_PROCESS_A_PARTICIPANTS.md`
- **Reporting workflow:** `05_PROCESS_C_REPORTING.md`
- **Shared runtime behavior:** `06_SHARED_APPLICATION_CONTRACTS.md`
- **Physical DB design:** `07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- **HTTP/API contract:** `08_API_SPECIFICATION.md`
- **Security/privacy:** `09_SECURITY_AND_PRIVACY.md`
- **Document generation:** `10_DOCUMENTS_AND_TEMPLATES.md`
- **Legal/calculation behavior:** `11_LEGAL_RULES_AND_CALCULATION_ENGINE.md`
- **Frontend behavior:** `12_UI_UX_AND_SCREENS.md`
- **Bank reconciliation:** `13_BANK_IMPORT_AND_RECONCILIATION.md`
- **Async/scheduled work:** `14_BACKGROUND_JOBS_AND_SCHEDULER.md`
- **Test/release gates:** `15_TEST_PLAN_AND_QUALITY_GATES.md`
- **Deployment:** `16_DEPLOYMENT_AND_DOCKER.md`
- **Backup/restore:** `17_BACKUP_RESTORE_AND_DISASTER_RECOVERY.md`
- **Observability/operations:** `18_OBSERVABILITY_AND_OPERATIONS.md`
- **Implementation order:** `19_IMPLEMENTATION_PLAN_AND_MILESTONES.md`

---

## Documentation status

Current specification baseline:

- 01 — complete
- 02 — complete
- 03 — complete
- 04 — complete
- 05 — complete
- 06 — complete
- 07 — complete
- 08 — complete
- 09 — complete
- 10 — complete
- 11 — complete
- 12 — complete
- 13 — complete
- 14 — complete
- 15 — complete
- 16 — complete
- 17 — complete
- 18 — complete
- 19 — complete

All 19 specifications are v0.1 and maintained as Markdown in `docs/specs/`. They already include the changes from ADR-0001 (Django), so they are newer than the Word originals in `docs/archive/word-v0.1/`.

---

## Documentation maintenance

When a contract changes:
- update the authoritative specification;
- update dependent specifications if required;
- update tests and implementation together;
- record schema/API compatibility implications;
- do not leave contradictory requirements in active documentation.

Documentation changes that alter externally observable application behavior must be reviewed with the same care as code changes.
