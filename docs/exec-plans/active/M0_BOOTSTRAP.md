# M0 — Repository Bootstrap

**Status:** ACTIVE  
**Milestone:** M0  
**Version:** v0.1  
**Primary goal:** create a reproducible development skeleton that can be started, tested and evolved safely before business features are implemented.

---

## 1. Purpose

M0 establishes the technical foundation of the repository.

At the end of this milestone, a developer or an AI coding agent must be able to clone the repository, provide local development configuration, start the full application stack, run the initial database migration, open the web application, call the API health endpoints and execute the initial CI quality checks.

M0 deliberately excludes business functionality.

---

## 2. Authoritative specifications

Before implementing M0, read:

- `AGENTS.md`
- `docs/README.md`
- `docs/specs/01_MASTER_ARCHITECTURE.md`
- `docs/specs/06_SHARED_APPLICATION_CONTRACTS.md`
- `docs/specs/07_DATABASE_SCHEMA_AND_MIGRATIONS.md`
- `docs/specs/09_SECURITY_AND_PRIVACY.md`
- `docs/specs/14_BACKGROUND_JOBS_AND_SCHEDULER.md`
- `docs/specs/15_TEST_PLAN_AND_QUALITY_GATES.md`
- `docs/specs/16_DEPLOYMENT_AND_DOCKER.md`
- `docs/specs/18_OBSERVABILITY_AND_OPERATIONS.md`
- `docs/specs/19_IMPLEMENTATION_PLAN_AND_MILESTONES.md`

If an implementation detail in this plan conflicts with an authoritative specification, the specification wins and the conflict must be reported.

---

## 3. Milestone outcome

The repository must contain a working foundation for:

- Next.js + TypeScript frontend;
- Django + Django REST Framework backend;
- PostgreSQL;
- Django ORM;
- Django migrations;
- Docker Compose;
- Caddy reverse proxy;
- background worker process;
- scheduler process;
- basic structured logging;
- basic health/readiness endpoints;
- CI checks;
- local development configuration;
- initial automated tests.

The architecture remains a modular monolith.

### Starting point

The repository already contains a Django project scaffold under `backend/` (project package `davinciflow`, app `core`, PostgreSQL configured, virtualenv and `requirements.txt`) and a Next.js app under `frontend/`. M0 extends these; it does not recreate them. See `docs/adr/0001-django-backend-stack.md` for the stack decision and the Django-specific rules.

Known gaps to close in M0:

- database credentials and `SECRET_KEY` are hard-coded in `backend/davinciflow/settings.py` and must move to environment configuration;
- `django.contrib.admin` must not be exposed in production configuration.

---

## 4. In scope

### Repository foundation

Create and organize:

```text
/
├── AGENTS.md
├── README.md
├── .gitignore
├── .env.example
├── compose.yaml
├── backend/          # Django + DRF
├── frontend/         # Next.js
├── docs/
│   ├── README.md
│   ├── specs/
│   └── exec-plans/
├── infra/
│   ├── caddy/
│   └── docker/
├── templates/
├── tests/
└── scripts/
```

The exact internal structure under `backend/` and `frontend/` may be refined during implementation, but it must remain simple and documented.

### Backend bootstrap

Extend the existing Django scaffold into a Django + DRF application with:

- environment-driven settings and a clear project/app boundary;
- configuration loading from environment;
- `/api/v1/health/live`;
- `/api/v1/health/ready`;
- PostgreSQL connectivity;
- Django ORM configuration for PostgreSQL;
- Django migrations setup;
- structured application logging;
- shared error-handling foundation;
- test configuration.

### Frontend bootstrap

Create a Next.js + TypeScript application with:

- basic application shell;
- environment-aware API base configuration;
- initial page proving the application loads;
- minimal API health integration or health display where appropriate;
- TypeScript strictness suitable for production development;
- linting and unit-test foundation.

Do not implement business screens in M0.

### Database bootstrap

Create:

- PostgreSQL service;
- constraint naming convention and model base classes;
- Django migrations configuration;
- initial migration establishing only the minimum technical foundation required by the specifications;
- migration execution path for local development and CI.

Do not create the full business schema unless it is technically required for bootstrap.

### Container bootstrap

Provide development containers/services for:

- `web`;
- `api`;
- `worker`;
- `scheduler`;
- `postgres`;
- `caddy`.

The worker and scheduler may initially be skeletal processes, but they must start cleanly and establish the runtime boundaries defined by the architecture.

### Reverse proxy

Create a Caddy configuration suitable for local/staging architecture with:

- frontend routing;
- `/api/*` routing to Django (gunicorn);
- no direct public database exposure;
- configuration that can later be hardened for VPN-only production access.

### Quality foundation

Establish initial checks for:

Backend:
- formatting/linting;
- static typing;
- unit tests;
- basic API tests.

Frontend:
- linting;
- TypeScript typecheck;
- unit-test foundation.

Repository:
- migration check;
- Docker Compose configuration validation;
- CI workflow.

---

## 5. Explicitly out of scope

Do not implement in M0:

- Course CRUD;
- Trainer CRUD;
- TrainerAssignment;
- participants;
- enrollments;
- payment plans;
- bank import;
- payment allocations;
- trainer contracts;
- insurance declarations;
- fee calculations;
- legal-rule calculations;
- compliance batches;
- documents/templates business logic;
- accounting exports;
- production backup implementation;
- production monitoring stack;
- production authentication flow;
- complete RBAC;
- production WireGuard configuration.

M0 may create extension points or empty modules for later milestones, but must not implement unfinished business behavior.

---

## 6. Required repository conventions

### Python

Use a modern supported Python version compatible with the selected Django and Django REST Framework versions.

The backend must use:

- explicit dependency management;
- deterministic lockfile or equivalent reproducible dependency resolution;
- `Decimal` for future financial calculations;
- timezone-aware datetimes;
- clear application/domain/infrastructure boundaries.

The selected dependency-management approach must be documented in `README.md`. Decision (ADR-0001): `pip` with a fully pinned `backend/requirements.txt` generated by `pip freeze`, saved as UTF-8 (Windows PowerShell `>` writes UTF-16, which breaks some tools).

### TypeScript

Use:

- strict TypeScript;
- explicit environment variable handling;
- typed API integration;
- no business-rule duplication in frontend code.

### Environment configuration

Create `.env.example` with development-safe placeholders only.

It must not contain real credentials.

At minimum prepare configuration keys for:

```text
APP_ENV=
DATABASE_URL=
APP_SECRET=
WEB_BASE_URL=
API_BASE_URL=
```

Additional keys may be added only when required by the bootstrap implementation.

Real `.env` files must be ignored by Git.

---

## 7. Health endpoints

### `GET /api/v1/health/live`

Purpose: process liveness.

Expected behavior:

- returns HTTP `200` while the API process is alive;
- must not depend on optional external systems;
- must be fast;
- must not expose secrets or sensitive configuration.

Example shape:

```json
{
  "status": "ok"
}
```

### `GET /api/v1/health/ready`

Purpose: service readiness.

Expected behavior:

- verifies required runtime dependencies for serving application requests;
- at minimum verifies PostgreSQL connectivity;
- returns HTTP `200` when ready;
- returns non-2xx when the application cannot safely serve requests;
- does not expose credentials, connection strings or stack traces.

A readiness failure must be observable in logs.

---

## 8. Initial database migration

M0 must prove that Django migrations are operational.

The initial migration should create only the technical schema elements justified by the specifications and current bootstrap needs.

Requirements:

- migration can be applied to an empty PostgreSQL database;
- migration can be verified in CI;
- `python manage.py showmigrations` shows all migrations applied after migration;
- no manual schema changes are needed;
- migration files are committed to source control.

If no application tables are required yet, an intentionally minimal baseline migration is acceptable.

Do not invent future business columns just to fill the migration.

---

## 9. Worker bootstrap

The worker service must:

- use the same application configuration model as the API;
- start successfully;
- establish a clear process entry point;
- log startup/shutdown;
- support clean termination;
- not process fake business jobs.

If the background job schema is not introduced until a later milestone, the M0 worker may remain an idle/skeletal process.

Do not introduce Redis, Celery, Kafka or another external queue.

---

## 10. Scheduler bootstrap

The scheduler service must:

- have a separate process entry point;
- share application configuration safely;
- start and stop cleanly;
- not execute legal/compliance/business schedules in M0;
- leave room for the PostgreSQL advisory-lock model defined by the scheduler specification.

Do not create fake scheduled business activity.

---

## 11. Logging foundation

Backend, worker and scheduler must emit structured logs suitable for later collection.

At minimum include:

- timestamp;
- level;
- service/process name;
- message;
- request correlation identifier when applicable.

Do not log:

- secrets;
- passwords;
- complete sensitive identifiers;
- production-like personal data.

Frontend browser logging must be minimal and must not leak sensitive data.

---

## 12. Caddy and network boundaries

The local Compose topology must reflect the intended production trust boundaries.

Requirements:

- PostgreSQL is reachable only from required internal services;
- direct database publication to the host is avoided unless explicitly justified for local development;
- API and frontend communicate over Docker networks;
- Caddy is the intended HTTP entry point;
- production topology remains compatible with VPN-only access.

Any development-only port exposure must be clearly marked as such and must not silently carry into production configuration.

---

## 13. Developer experience

The repository must define a small, documented command surface for common tasks.

During M0, establish commands or scripts for at least:

- start development stack;
- stop development stack;
- view service logs;
- run backend tests;
- run frontend tests;
- run lint/typecheck;
- apply migrations;
- validate Compose configuration.

The exact commands are implementation decisions made during M0 and must be documented in `README.md`.

Prefer a small stable interface over many ad-hoc shell commands.

---

## 14. Initial tests

M0 must include automated tests for at least:

### Backend

- liveness endpoint returns `200`;
- readiness endpoint returns `200` with reachable test PostgreSQL;
- readiness fails safely when required DB connectivity is unavailable;
- application can initialize under test configuration.

### Database

- migrations apply from an empty database;
- all migrations are applied and `makemigrations --check` reports no drift.

### Frontend

- application shell renders;
- basic test framework is operational.

### Integration

- Docker Compose configuration is valid;
- API can connect to PostgreSQL in the test/integration environment.

Tests must use synthetic data only.

---

## 15. CI baseline

Create CI that runs on pull requests and/or branch pushes as appropriate.

At minimum it must verify:

1. backend lint/format policy;
2. backend typing;
3. backend tests;
4. frontend lint;
5. frontend typecheck;
6. frontend tests;
7. migration application against PostgreSQL;
8. Compose configuration validation.

A failing required check must make CI fail.

Do not configure CI to ignore known failures.

---

## 16. Security baseline

M0 must establish these controls:

- no secrets committed;
- `.env` ignored;
- `.env.example` contains placeholders only;
- dependency files are committed;
- service containers do not run with unnecessary privileges;
- PostgreSQL is not publicly exposed;
- application errors do not expose stack traces to normal clients;
- development/test data is synthetic;
- security-sensitive defaults are documented.

Production hardening is completed in later milestones, but M0 must not introduce insecure architectural shortcuts.

---

## 17. Suggested implementation sequence

Implement M0 in this order:

### M0.1 — Repository skeleton

- create directories;
- create base configuration files;
- confirm documentation paths;
- add `.gitignore`;
- add `.env.example`.

### M0.2 — Backend skeleton

- Django/DRF;
- configuration;
- logging;
- health endpoints;
- Django ORM;
- test setup.

### M0.3 — PostgreSQL and Django migrations

- PostgreSQL Compose service;
- DB connection;
- Django migrations;
- baseline migration;
- migration test.

### M0.4 — Frontend skeleton

- Next.js;
- TypeScript;
- application shell;
- frontend test/lint/typecheck setup.

### M0.5 — Worker and scheduler skeleton

- entry points;
- configuration;
- structured startup/shutdown logs;
- clean container execution.

### M0.6 — Caddy and Compose integration

- networks;
- service dependencies;
- reverse proxy;
- health checks;
- local full-stack startup.

### M0.7 — CI

- backend checks;
- frontend checks;
- migration checks;
- Compose validation.

### M0.8 — Documentation and final verification

- update `README.md` with actual commands;
- verify `.env.example`;
- run all M0 acceptance checks;
- record any intentionally deferred work.

---

## 18. Required implementation report

When the implementer (developer or AI coding agent) finishes the milestone, they must report:

### Files created/changed

Group by:
- root/repository;
- backend;
- frontend;
- infrastructure;
- tests;
- CI;
- documentation.

### Architectural decisions

List any implementation choices not already fixed by the specifications, including:

- Python dependency manager;
- frontend package manager;
- test frameworks;
- lint/type tools;
- local command interface;
- health-check implementation details.

### Commands executed

List the exact commands used for verification.

### Test results

Report pass/fail for:

- backend;
- frontend;
- migrations;
- Compose validation;
- integration smoke test.

### Outstanding issues

Explicitly list:
- specification ambiguities;
- deferred work;
- known failures;
- environment limitations.

Do not hide or reclassify failed acceptance criteria as completed.

---

## 19. Acceptance criteria

M0 is complete only when all applicable criteria below pass.

### Repository

- [ ] repository structure is present and coherent;
- [ ] root `AGENTS.md` is present;
- [ ] `README.md` documents actual bootstrap commands;
- [ ] `.gitignore` protects local secrets and generated artifacts;
- [ ] `.env.example` is present and safe.

### Backend

- [ ] Django starts successfully;
- [ ] `GET /api/v1/health/live` returns `200`;
- [ ] `GET /api/v1/health/ready` returns `200` when PostgreSQL is ready;
- [ ] readiness fails safely when PostgreSQL is unavailable;
- [ ] backend logging is structured;
- [ ] backend tests pass.

### Database

- [ ] PostgreSQL starts in the development stack;
- [ ] Django migrations are configured;
- [ ] migration from empty DB succeeds;
- [ ] database reaches migration head;
- [ ] migration test passes.

### Frontend

- [ ] Next.js starts successfully;
- [ ] application shell loads;
- [ ] TypeScript typecheck passes;
- [ ] lint passes;
- [ ] frontend tests pass.

### Background runtime

- [ ] worker process starts and stops cleanly;
- [ ] scheduler process starts and stops cleanly;
- [ ] neither performs unauthorized/fake business work.

### Containers / networking

- [ ] `web`, `api`, `worker`, `scheduler`, `postgres`, and `caddy` are represented in Compose;
- [ ] full local stack starts successfully;
- [ ] Caddy can route frontend and API requests;
- [ ] PostgreSQL is not publicly exposed by the production-intended configuration;
- [ ] Compose validation passes.

### CI

- [ ] required backend checks run;
- [ ] required frontend checks run;
- [ ] migration test runs against PostgreSQL;
- [ ] Compose configuration validation runs;
- [ ] CI fails when a required quality gate fails.

### Security

- [ ] no real secrets are committed;
- [ ] no real personal data is present;
- [ ] production-style sensitive values are absent from logs;
- [ ] development configuration does not weaken the intended production trust boundaries.

---

## 20. Milestone exit gate

Before moving this file from:

`docs/exec-plans/active/M0_BOOTSTRAP.md`

to:

`docs/exec-plans/completed/M0_BOOTSTRAP.md`

all mandatory acceptance criteria must be satisfied.

The final M0 commit should leave the repository in a state where the next milestone can begin with the first real application foundation rather than repairing bootstrap infrastructure.

---

## 21. First AI coding agent task

Recommended first implementation instruction:

> Read `AGENTS.md`, `docs/README.md`, the M0 authoritative specifications listed in `docs/exec-plans/active/M0_BOOTSTRAP.md`, and this execution plan. Inspect the repository before changing files. Implement only milestone M0. Do not implement business entities or business workflows. First produce a short implementation plan, then make the changes. Run every applicable M0 quality check and report files changed, architectural choices, commands executed, test results and unresolved issues. Do not weaken tests or specifications to make the milestone pass.
