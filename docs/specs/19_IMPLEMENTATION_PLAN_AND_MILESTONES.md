**19 — IMPLEMENTATION PLAN &  
MILESTONES**

**v0.1**

Execution specification for turning documents 01–18 into working software through controlled vertical slices, quality gates, staging validation and production rollout.

| **Status:** IMPLEMENTATION BASELINE • System: Course Administration Platform • Primary delivery model: AI-assisted development with human approval at legal, financial and production gates. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

<img src="assets/19/media/image1.png" style="width:7.1in;height:1.90864in" />

# Съдържание

1.  1\. Purpose and implementation principles

2.  2\. Source specifications and authority order

3.  3\. Delivery model and critical path

4.  4\. Workstreams and ownership

5.  5\. Milestone map M0–M10

6.  6\. M0 — Specification baseline

7.  7\. M1 — Development foundation

8.  8\. M2 — Secure application core

9.  9\. M3 — Process B core

10. 10\. M4 — Process B finance, documents and compliance

11. 11\. M5 — Process A core

12. 12\. M6 — Bank import and reconciliation

13. 13\. M7 — Process C reporting and exports

14. 14\. M8 — Cross-cutting hardening

15. 15\. M9 — Staging, UAT and operational readiness

16. 16\. M10 — Production launch and stabilization

17. 17\. First coding sequence and first commits

18. 18\. Vertical-slice implementation rules

19. 19\. Backlog and task specification contract

20. 20\. Branching, review and CI workflow

21. 21\. Data migration and seed strategy

22. 22\. Release, rollback and feature flags

23. 23\. AI development operating model

24. 24\. Risk register and decision gates

25. 25\. Definition of Ready / Definition of Done

26. 26\. Traceability and change control

27. 27\. Required implementation artifacts

28. 28\. Immediate next actions

# 1. Purpose and implementation principles

This document is the execution bridge between the design baseline (01–18) and the source code. It defines the order in which the system is built, the dependencies between work packages, the exit criteria for every milestone, and the point at which a feature may move from design to implementation, staging and production.

- Build the system as a modular monolith: Next.js + TypeScript frontend, Django/DRF (Python) backend, PostgreSQL, Docker Compose and VPN-only production access.

- Implement business capabilities as vertical slices rather than large horizontal layers that remain unusable for long periods.

- Process B (trainers, contracts, fees and compliance) is the first full business process because it carries the highest legal/financial complexity and therefore validates the architecture early.

- No financial, compliance or legal behavior is invented during coding. When a required rule is missing or ambiguous, implementation stops at a documented decision gate.

- Production is not an extension of development. It requires security, restore, observability, migration and release gates defined in documents 09, 15, 16, 17 and 18.

- Data is authoritative; generated documents, exports and read models are projections or evidence derived from versioned source facts.

# 2. Source specifications and authority order

Implementation must always be traceable to the specification set. If documents overlap, use the following authority order unless a later ADR explicitly changes it.

| **Ref** | **Specification**                | **Implementation authority**                                                    |
|---------|----------------------------------|---------------------------------------------------------------------------------|
| 01      | Architecture & Concept           | System boundaries, technology stack, deployment model and high-level decisions. |
| 02      | Domain Model                     | Entity ownership, relationships and domain semantics.                           |
| 03–05   | Process specifications           | Workflow, state machines and business actions for Processes B, A and C.         |
| 06      | Shared Application Contracts     | Cross-cutting API/runtime contracts: auth, errors, idempotency, audit, jobs.    |
| 07      | Database Schema & Migrations     | Physical PostgreSQL schema, constraints, migrations and locking.                |
| 08      | API Specification                | Canonical endpoints, DTOs, permissions and response contracts.                  |
| 09      | Security & Privacy               | Security controls, PII handling, network and secrets rules.                     |
| 10      | Documents & Templates            | Document lifecycle, template versioning and render pipeline.                    |
| 11      | Legal Rules & Calculation Engine | Versioned legal rules, deterministic calculations and fixtures.                 |
| 12      | UI / UX & Screens                | Routes, screen contracts and action presentation.                               |
| 13      | Bank Import & Reconciliation     | Import, fingerprinting, suggestions, allocations and reconciliation.            |
| 14      | Background Jobs & Scheduler      | Job state machine, scheduler and outbox execution model.                        |
| 15      | Test Plan & Quality Gates        | Test layers, CI gates and release quality requirements.                         |
| 16      | Deployment & Docker              | Runtime topology, images, Compose, deployment and rollback.                     |
| 17      | Backup / Restore / DR            | Recovery architecture, RPO/RTO, restore drills and DR runbooks.                 |
| 18      | Observability & Operations       | Logs, metrics, dashboards, alerts, incidents and operations.                    |

| **Conflict rule:** A coding task must not silently reconcile conflicting specifications. The developer/AI records the conflict, identifies the affected references and waits for an explicit architecture/domain decision. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 3. Delivery model and critical path

The delivery model uses milestone-based vertical slices. Each milestone must produce runnable software and measurable evidence, not only partially completed layers. The critical path is Platform → Secure Core → Process B → Process A/Banking → Process C → Hardening → Staging/UAT → Production.

<img src="assets/19/media/image2.png" style="width:7in;height:3.46729in" />

- Platform work begins first and continues as shared infrastructure for all later processes.

- Documents & Legal Rules can proceed in parallel after the domain/API contracts they depend on are stable.

- Operations and quality are continuous workstreams. They are not postponed until the end.

- No milestone is complete because “the code exists”; the milestone is complete only when its exit gate is satisfied in CI and the designated environment.

# 4. Workstreams and ownership

| **ID**   | **Workstream**      | **Scope**                                                                         | **Dependency**    |
|----------|---------------------|-----------------------------------------------------------------------------------|-------------------|
| WS-PLAT  | Platform foundation | Repository, Docker, CI, auth, RBAC, audit, shared runtime, migrations.            | Critical          |
| WS-B     | Process B           | Trainer → assignment → contract → acceptance → calculation → payout → compliance. | Critical          |
| WS-A     | Process A           | Participant → enrollment → payment plan → allocations → refund/close.             | After B core      |
| WS-BANK  | Banking             | Import profiles, parsers, fingerprints, suggestions, reconciliation.              | After A core      |
| WS-C     | Process C           | Reporting periods, dashboards, accounting exports, reconciliation issues.         | After A+B facts   |
| WS-DOC   | Documents           | Templates, render jobs, immutable generated evidence, signed copies.              | Parallel after M3 |
| WS-LEGAL | Legal/calculation   | Rule sets, calculation fixtures, due-date engine.                                 | Critical for M4   |
| WS-QA    | Quality             | Unit/integration/E2E/security/migration/visual tests.                             | Continuous        |
| WS-OPS   | Operations          | Deployment, backup, observability, runbooks, drills.                              | Continuous        |

# 5. Milestone map M0–M10

| **Milestone** | **Name**                     | **Primary scope**                                                                         | **Exit evidence**                            |
|---------------|------------------------------|-------------------------------------------------------------------------------------------|----------------------------------------------|
| M0            | Specification baseline       | 01–19 accepted; unresolved decisions listed; implementation backlog can be generated.     | Docs + ADR register                          |
| M1            | Development foundation       | Monorepo, local Docker, CI, health endpoints, Django migrations, basic test harness.                | docker compose up + green CI                 |
| M2            | Secure application core      | Login/session, roles, company scope, audit, Course CRUD, shared API conventions.          | Secure vertical slice                        |
| M3            | Process B core               | Trainer + TrainerAssignment + contract workflow + state transitions.                      | Usable trainer workspace                     |
| M4            | Process B finance/compliance | Insurance data, rulesets, calculation, acceptance, payout, documents, compliance batches. | Trainer lifecycle complete                   |
| M5            | Process A core               | Participant/Payer/Enrollment/PaymentPlan/Installment/Refund.                              | Revenue workflow complete except bank import |
| M6            | Bank import & reconciliation | Import profiles, file ingestion, normalization, matching suggestions, allocations.        | Bank-to-business evidence                    |
| M7            | Process C                    | Reporting periods, company dashboards, accounting export, reconciliation center.          | Operational reporting pack                   |
| M8            | Cross-cutting hardening      | Performance, privacy, documents, jobs, failure handling, security, full quality gates.    | Release candidate                            |
| M9            | Staging/UAT readiness        | Production-like staging, restore drill, operator runbooks, UAT and release rehearsal.     | Go-live candidate                            |
| M10           | Production launch            | Controlled deployment, verification, monitoring and stabilization window.                 | Production baseline                          |

# 6. M0 — Specification baseline

M0 is complete when the specification set is good enough for implementation tasks to be deterministic. It does not mean every future feature is known; it means the first implementation sequence has no hidden design dependency.

- Documents 01–19 are stored in the repository under /docs/specs with stable filenames and version identifiers.

- Known deltas identified in later documents are either applied to the authoritative model/schema/API documents or recorded as explicit pending ADRs.

- Canonical terms are fixed: Course, Trainer, TrainerAssignment, Enrollment, BankTransaction, PaymentAllocation, ReportingPeriod and the shared runtime entities.

- No unresolved question blocks M1–M3. Questions that only affect later milestones may remain in the decision backlog.

- Initial seed/reference data strategy is approved: roles, permissions, company, currencies, document types, legal-rule fixtures.

| **Exit gate:** Architecture/domain owner confirms: “Implementation may start with M1. No business rule may be inferred beyond the approved specifications.” |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 7. M1 — Development foundation

M1 creates the smallest reproducible engineering environment in which every later feature can be developed and tested.

| **\#** | **Work item**        | **Required outcome**                                                            |
|--------|----------------------|---------------------------------------------------------------------------------|
| 1      | Initialize monorepo  | backend, frontend (generated API client in frontend/lib/api-client), docs, infra, templates, tests.         |
| 2      | Local Docker Compose | web, api, db; health checks; isolated dev volumes.                              |
| 3      | Backend bootstrap    | Django settings (env-driven), structured logging, request_id middleware, /health/live, /health/ready. |
| 4      | Frontend bootstrap   | Next.js App Router, TypeScript strict mode, shell, error boundary.              |
| 5      | Database bootstrap   | Django DB configuration, migrations, core 0001_core_auth skeleton.                 |
| 6      | CI baseline          | lint, type-check, unit tests, integration DB startup, migration up/down test.   |
| 7      | OpenAPI client       | Generate typed TypeScript client from drf-spectacular OpenAPI.                          |
| 8      | Developer contract   | README + commands: bootstrap, test, migrate, seed, reset-dev-db.                |

- No business process code beyond a trivial reference entity is required in M1.

- CI must be reproducible without access to production secrets or external production services.

- All schema changes already go through Django migrations; manual database edits are prohibited.

# 8. M2 — Secure application core

M2 proves the application security model and the full request path before sensitive financial workflows are added.

- Company, User, Role, Permission and UserRole are implemented with company scoping.

- Authentication/session lifecycle is implemented according to 06 and 09, including logout and session invalidation.

- RBAC middleware/dependencies enforce permissions in the API; frontend only reflects allowed actions and is never the security boundary.

- AuditEvent is written for security-sensitive and business mutation actions.

- Course CRUD is the first complete business vertical slice.

- API error envelope, request/correlation IDs, idempotency infrastructure and optimistic concurrency primitives are active.

- Base application shell and permission-aware navigation are implemented.

<img src="assets/19/media/image3.png" style="width:7.1in;height:3.00545in" />

| **M2 exit gate:** An ADMIN can sign in over the approved environment, create/update a Course through Next.js → Django/DRF → PostgreSQL, observe an AuditEvent, and the same scenario passes API/integration/E2E tests. |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 9. M3 — Process B core

M3 begins the primary business process. The objective is not yet tax calculation; it is to establish the trainer master data, assignment workflow and contract lifecycle correctly.

- Trainer CRUD with protected PII fields, masked read models and uniqueness/fingerprint rules.

- TrainerAssignment creation linked to Course and Trainer, with the approved state machine and allowed_actions.

- Assignment validation: dates, currency, gross fee, required trainer facts and company scope.

- TrainerContract creation/versioning and contract document generation through the async document pipeline.

- Contract approval/activation actions with audit and immutable historical versions.

- UI: trainer list/detail, assignment workspace, contract tab, blockers and next actions.

- All commands are idempotent where required and enforce optimistic concurrency.

| **Slice** | **Vertical slice**  | **Evidence**                           |
|-----------|---------------------|----------------------------------------|
| B-1       | Create Trainer      | Trainer master + audit + masking       |
| B-2       | Create Assignment   | DRAFT assignment linked to Course      |
| B-3       | Prepare Contract    | versioned contract facts               |
| B-4       | Generate Contract   | async document job + GeneratedDocument |
| B-5       | Activate Assignment | state transition + prerequisites       |

# 10. M4 — Process B finance, documents and compliance

M4 completes Process B from service completion to payout and compliance preparation. This milestone has the strongest legal-rule and financial-test requirements.

- InsuranceDeclaration and InsuranceMonthStatus capture facts only; no hidden assumptions are inserted by the UI or backend.

- LegalRuleSet selection is deterministic by effective date and company/jurisdiction context; calculations pin the exact ruleset version.

- FeeCalculation is implemented as a pure deterministic engine with snapshot inputs, explicit rounding and revision rather than in-place mutation.

- Acceptance workflow creates immutable acceptance evidence and unlocks calculation/payout only when prerequisites pass.

- TrainerPayout lifecycle is implemented, including bank evidence/reconciliation hooks.

- Document types: contract, insurance declaration, acceptance protocol, calculation evidence, official/derived payment documents as defined by 10.

- ComplianceBatch supports D1/D6/Art.55/Art.73 logical payload preparation with statuses, validation and exports; external submission remains human-controlled in v0.1.

- Due-date and reminder logic runs through 14 Background Jobs & Scheduler.

| **Blocking quality gate:** Every supported calculation scenario has a named legal fixture and expected result. A calculation path without a verified fixture is not production-ready. |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 11. M5 — Process A core

M5 implements the participant/revenue domain without participant login or LMS functionality.

- Participant and Payer master data with deduplication strategy and privacy controls.

- Enrollment workflow with DRAFT → ACTIVE → CLOSED/CANCELLED rules.

- Price, discounts and final contractual amount are explicit facts.

- PaymentPlan and N Installments support one payment, several installments and custom schedules.

- PaymentAllocation supports partial payments, one bank transaction across multiple installments, and enrollment-level credit.

- EnrollmentCancellation, Refund and SalesDocument workflows are implemented.

- Paid/outstanding/overdue are derived values, not manually maintained fields.

- UI exposes operator-centric administration only; there is no participant portal.

# 12. M6 — Bank import and reconciliation

M6 connects the internal financial facts to bank evidence. It must be deterministic, duplicate-safe and auditable.

- BankAccount and versioned BankImportProfile are implemented.

- CSV/XLSX adapter contract is implemented with bank-specific parser versions.

- Import file hash and transaction fingerprint prevent duplicate ingestion.

- Normalized BankTransaction is immutable except for controlled reconciliation metadata.

- Matching engine produces ranked suggestions; v0.1 does not auto-allocate without human confirmation.

- Confirmed PaymentAllocation supports split and partial cases with transaction-safe balance constraints.

- Reversal creates compensating/reversal evidence rather than deleting history.

- Reconciliation supports participant receipts, refunds and trainer payouts.

| **M6 exit gate:** A bank file can be imported twice without duplication; a payment can be matched and allocated; balances update correctly; the allocation can be reversed without losing history. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 13. M7 — Process C reporting and exports

M7 turns the facts already produced by Processes A and B into controlled reporting periods and accounting exports without becoming a full accounting ERP.

- ReportingPeriod lifecycle: OPEN/PREPARED/LOCKED (or the canonical states defined in 05/07).

- Company overview, course profitability operational view and reconciliation report are read-model driven.

- ReconciliationIssue records blocking and warning-level inconsistencies.

- AccountingExportProfile defines the external format/mapping; AccountingExportRun pins source period, profile version and control totals.

- Locked periods cannot silently change; post-lock corrections use explicit adjustment/revision flows.

- Annual operational pack and Art.73 preparation consume authoritative facts rather than re-entered spreadsheets.

# 14. M8 — Cross-cutting hardening

M8 converts a feature-complete system into a release candidate. It closes cross-cutting gaps that are intentionally implemented progressively during M1–M7.

| **Area**    | **M8 completion requirement**                                                                          |
|-------------|--------------------------------------------------------------------------------------------------------|
| Security    | MFA-ready/auth hardening, secrets, PII encryption/masking, headers, dependency scans, least privilege. |
| Documents   | Template regression, PDF/DOCX deterministic generation, signed/external evidence handling.             |
| Jobs        | Retry, lease/heartbeat, stale recovery, cancellation, scheduler misfire behavior.                      |
| Performance | Query/index review, list pagination, export/job limits, capacity guardrails.                           |
| Quality     | Full test matrix from 15, migration tests, visual tests, security tests, failure injection.            |
| Operations  | Metrics, logs, dashboards, alerts, runbooks, maintenance mode.                                         |
| Recovery    | Automated backups, off-site copy, restore procedure and verified restore rehearsal.                    |
| Privacy     | Retention/deletion implementation where approved, data export/handling controls.                       |

# 15. M9 — Staging, UAT and operational readiness

M9 validates the system in an environment that is operationally equivalent to production while using non-production data.

- Staging is deployed using the same Docker images and Compose topology as production, with environment-specific configuration only.

- Production-like VPN, Caddy/HTTPS, backup target, logging and monitoring are tested.

- A full migration from empty DB → current head is executed; upgrade rehearsal from previous release state is also executed when applicable.

- Restore drill recreates staging from backups and passes database/document reconciliation checks.

- UAT covers complete trainer lifecycle, participant payment lifecycle, bank import, reporting export and recovery of expected operator errors.

- Runbooks are executed by the intended operator/admin, not only by the developer.

- Release candidate image digests are frozen after M9 quality gates pass.

| **Go-live decision:** Production launch requires explicit approval that M9 release gates from 15 are green, no unresolved Sev-1/Sev-2 defect exists, and backup/restore + rollback have been demonstrated. |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 16. M10 — Production launch and stabilization

29. Create/verify the production backup and recovery preconditions before the first deployment.

30. Deploy pinned image digests through the approved production runbook; do not build on the production host.

31. Run Django migrations (`manage.py migrate`) using the migration job/command defined in 16.

32. Run smoke tests: VPN access, login, Course read/write, trainer workspace, document job, background worker, DB connectivity and audit event.

33. Verify dashboards/alerts and backup schedules immediately after launch.

34. Operate a stabilization window with elevated review of errors, job failures, database growth and operator feedback.

35. Record the production baseline: git commit/tag, image digests, migration head, template versions and active LegalRuleSet versions.

| **Production rule:** Emergency fixes still pass a minimal CI/security test gate and produce an auditable release record. Direct edits to production source code or database schema are prohibited. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 17. First coding sequence and first commits

The first code should establish repeatable engineering controls before business complexity. The following sequence is the recommended initial commit series.

| **Seq** | **Suggested commit**                                 | **Scope**                                                             |
|---------|------------------------------------------------------|-----------------------------------------------------------------------|
| 01      | chore(repo): initialize monorepo                     | Folder structure, README, editorconfig, lint/type tooling.            |
| 02      | chore(dev): add local Docker Compose                 | PostgreSQL + API + Web local bootstrap.                               |
| 03      | feat(api): bootstrap Django/DRF runtime                 | settings, logging, health endpoints, OpenAPI metadata.                |
| 04      | feat(web): bootstrap Next.js shell                   | App Router, TypeScript strict, app shell, API client placeholder.     |
| 05      | feat(db): configure PostgreSQL and Django migrations                 | DB settings, constraint naming convention, 0001 migration.                    |
| 06      | ci: add quality pipeline                             | lint, types, pytest, DB integration, migration test, frontend checks. |
| 07      | feat(auth): implement session and RBAC core          | Company/User/Role/Permission, login/logout, protected route.          |
| 08      | feat(audit): implement AuditEvent                    | mutation/security audit helper and tests.                             |
| 09      | feat(course): implement Course vertical slice        | DB + API + UI + audit + E2E.                                          |
| 10      | feat(trainer): implement Trainer vertical slice      | PII model, API, UI, masking, tests.                                   |
| 11      | feat(trainer-assignment): create assignment workflow | First Process B workflow root.                                        |

# 18. Vertical-slice implementation rules

- Every business slice includes schema/migration (if needed), domain/service logic, API endpoint, permission check, audit event, frontend/read model, automated tests and documentation update.

- Do not implement a “complete database layer” for future features before their workflow is specified; add schema incrementally through reviewed migrations.

- Domain services own business rules. React components do not calculate taxes, determine workflow transitions or decide compliance eligibility.

- API routes remain thin: authentication/authorization, DTO validation, service invocation and response mapping.

- Financial and compliance commands define explicit transaction boundaries and concurrency behavior.

- Background jobs receive immutable identifiers/snapshots and remain retry-safe/idempotent.

- Any new entity/status/error code/endpoint that changes the specification baseline must update the relevant document before or with the code change.

# 19. Backlog and task specification contract

Each implementation task must be small enough to review and test independently. A task is not accepted if it only says “implement trainer module”.

| **Task template:** FEATURE / SOURCE SPECS / PRECONDITIONS / INPUT / BUSINESS RULES / AUTHORIZATION / TRANSACTION & LOCKING / AUDIT / OUTPUT / ERRORS / IDEMPOTENCY / TESTS / MIGRATION / UI IMPACT / DONE CRITERIA |
|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

| **Task field** | **Required content**                                      |
|----------------|-----------------------------------------------------------|
| Feature        | Verb + business object, e.g. “Accept trainer assignment”. |
| Source specs   | Exact document/section references.                        |
| Preconditions  | Required states, permissions and dependent facts.         |
| Input/output   | DTO fields and canonical response/read model.             |
| Business rules | Deterministic rules only; no inferred policy.             |
| Errors         | Stable error codes and HTTP status.                       |
| Audit          | Event name and minimum before/after metadata.             |
| Tests          | Unit + integration + API + E2E where appropriate.         |
| Done           | Observable acceptance criteria, not “code complete”.      |

# 20. Branching, review and CI workflow

- Use trunk-based development with short-lived feature branches and pull requests.

- Every PR references its implementation task and specification sections.

- No direct commits to the protected main branch.

- CI gates from 15 must pass before merge: formatting/lint, type checks, tests, migration checks and security/dependency gates appropriate to the change.

- Database migration and domain-model changes require explicit reviewer attention even if tests pass.

- Generated OpenAPI/client artifacts must be deterministic; drift is detected in CI.

- Production release tags identify the exact source revision and image digests.

# 21. Data migration and seed strategy

- Use Django migrations exclusively for production schema evolution.

- Initial seed data contains only controlled configuration/reference data: company bootstrap, roles/permissions, document types, job schedules and approved legal-rule fixtures.

- Development demo data is separate from production seed data and never contains real PII.

- Imports of legacy Excel/Word data, if needed later, are implemented as explicit migration/import utilities with dry-run, validation report and audit—not manual DB inserts.

- Every destructive/backfill migration follows the expand/contract and backup rules in 07, 16 and 17.

# 22. Release, rollback and feature flags

- Every production release has a version/tag, immutable image digests, migration head and release notes.

- Application rollback and database rollback are separate decisions. Database migrations are designed for safe forward recovery; destructive downgrade is not assumed.

- Feature flags may be used for incomplete UI exposure or staged activation, but never to bypass security, audit or data integrity rules.

- LegalRuleSet activation is data/configuration versioning and requires its own approval; it is not a generic feature flag.

- Rollback procedures are rehearsed in staging for releases with migration or infrastructure risk.

# 23. AI development operating model

AI may generate a large portion of the implementation, but it must operate as a specification-bound developer. The specification set is the contract; repository tests and CI are the verification layer.

- Give the AI one bounded task at a time, with exact source specifications and target files/modules.

- Require the AI to state assumptions before coding; unresolved business/legal assumptions are not accepted.

- Require tests in the same change as business logic.

- Require migrations for schema changes and forbid ad-hoc SQL against production.

- Require no unrelated refactors in a feature task unless separately approved.

- After implementation, run automated tests, lint/type checks, migration tests and the relevant E2E scenario; review the diff, not only the AI summary.

- Human approval remains mandatory for legal-rule fixtures, production deployment, secrets, security-sensitive permission changes and destructive data operations.

| **AI prompt skeleton:** “Implement \<feature\>. Authoritative references: \<docs/sections\>. Do not invent missing rules. Before coding, list impacted entities/endpoints/migrations/tests. Implement the smallest vertical slice. Run required quality gates and report exact results.” |
|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 24. Risk register and decision gates

| **Risk** | **Description**                              | **Impact**  | **Control / decision gate**                                                                |
|----------|----------------------------------------------|-------------|--------------------------------------------------------------------------------------------|
| R1       | Incorrect legal calculation                  | High        | RuleSet versioning + verified fixtures + accountant approval before production activation. |
| R2       | Silent duplicate bank import                 | High        | File hash + transaction fingerprint + idempotent import + reconciliation tests.            |
| R3       | PII leakage in logs/UI                       | High        | Masking/redaction, log policy, security tests and reviewer gate.                           |
| R4       | Schema change corrupts data                  | High        | Django-migrations-only, staging rehearsal, backup, migration integration tests.                      |
| R5       | Generated document differs from source facts | High        | Render-context snapshot/hash, template version pinning, document tests.                    |
| R6       | Job executes twice                           | High        | Idempotency keys, lease/heartbeat, unique constraints and retry tests.                     |
| R7       | Reporting diverges from operational facts    | Medium/High | Read-model derivation, reconciliation issues, locked-period semantics.                     |
| R8       | AI introduces unapproved behavior            | High        | Specification references, bounded tasks, human review, CI gates.                           |
| R9       | Backup exists but cannot restore             | High        | Scheduled restore drills and post-restore reconciliation.                                  |
| R10      | Scope expands into LMS/accounting ERP        | Medium      | Scope guard in 01 and milestone change-control gate.                                       |

# 25. Definition of Ready / Definition of Done

## 25.1 Definition of Ready — implementation task

- Authoritative specification sections are identified.

- Inputs, outputs, permissions and state preconditions are explicit.

- Expected error behavior is defined.

- If financial/legal: applicable LegalRuleSet/fixture decision is available.

- If schema change: migration approach and constraints are understood.

- Acceptance tests are writable before implementation begins.

## 25.2 Definition of Done — feature

- Code is merged only after required CI gates pass.

- API/UI behavior matches canonical contracts and permissions.

- Database constraints/migrations are included and tested.

- Audit, idempotency and concurrency requirements are implemented where applicable.

- Relevant unit/integration/API/E2E/security/document tests pass.

- No sensitive data leaks in logs or error responses.

- Specification and generated OpenAPI/client artifacts are updated if contract changed.

- Feature is demonstrable in the target environment with its acceptance scenario.

# 26. Traceability and change control

- Every user-visible business capability maps to one or more Process specification sections and API operations.

- Every database table/constraint maps to 02/07 and the owning process.

- Every legal calculation maps to a LegalRuleSet version and fixture.

- Every generated document maps to template version + source entity/revision.

- Every release maps to Git revision + Docker image digests + migration head + active configuration versions.

- Architecture Decision Records (ADRs) capture changes that alter established baseline decisions. The affected specification is then revised from v0.1 to the next controlled version.

# 27. Required implementation artifacts

| **Artifact group** | **Required outputs**                                                             |
|--------------------|----------------------------------------------------------------------------------|
| Repository         | README.md, CONTRIBUTING.md, .editorconfig, lint/type/test config                 |
| Web                | frontend Next.js application + generated API client integration                  |
| API                | backend Django modular-monolith (per-domain apps)                              |
| Database           | Django models, migrations, seed/reference data                       |
| Tests              | unit, integration, contract, E2E, migration, security, document regression       |
| Documents          | versioned template files + renderer + visual fixtures                            |
| Infra              | Dockerfiles, compose files, Caddy config, VPN/firewall runbooks                  |
| Ops                | backup/restore scripts, Prometheus/Loki/Grafana/Alloy configuration, alert rules |
| CI/CD              | quality pipeline, image build/push, staging deploy, production approval deploy   |
| Docs               | specifications 01–19 + ADRs + runbooks + release notes                           |

# 28. Immediate next actions

With document 19 accepted, the project can move from architecture/specification into implementation. The next actions should be executed in this exact order unless a blocking decision is discovered.

36. Create the Git repository and copy specifications 01–19 into /docs/specs.

37. Create an ADR/decision register and record any outstanding deltas from 03–18 that must be folded into the authoritative domain/schema/API documents.

38. Bootstrap M1: monorepo + local Docker Compose + Django/DRF + Next.js + PostgreSQL + Django migrations + CI.

39. Implement M2 authentication/RBAC/audit and the Course vertical slice.

40. Begin M3 with Trainer → TrainerAssignment. Do not start calculation/compliance until the Process B core state machine is executable and tested.

41. At the end of every milestone, run its exit gate and record evidence before opening the next critical-path milestone.

| **First code to write:** Repository/bootstrap code, not tax formulas and not document templates. The first business code after the secure core is Course, then Trainer, then TrainerAssignment. |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

| **Document**    | 19 — Implementation Plan & Milestones v0.1                                              |
|-----------------|-----------------------------------------------------------------------------------------|
| **Status**      | IMPLEMENTATION BASELINE                                                                 |
| **Depends on**  | 01–18                                                                                   |
| **Next action** | Start M1 Development Foundation / create repository and first executable vertical slice |
