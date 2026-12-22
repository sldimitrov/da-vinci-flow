# Da Vinci Flow

An internal web system for managing training courses. It covers the
administrative and financial work around a course:

- **Process B – Trainers, contracts and fees** (primary): trainer profiles,
  civil contracts, social-security status, fee calculation, taxes, D1/D6
  preparation, documents and audit trail.
- **Process A – Participant payments**: amounts due, instalments, bank
  transfers, payment matching, overdue tracking.
- **Process C – Company and accounting reports**: summaries, bank
  reconciliation, accounting exports.

The central business object is `Course`. The system is intentionally **not** a
full ERP or LMS.

> **Status:** early development (milestone M0, repository bootstrap). The
> specifications describe the target architecture; the code implements only
> part of it so far. See [Project status](#project-status).

---

## Tech stack

| Layer    | Technology                                   |
|----------|----------------------------------------------|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind 4 |
| Backend  | Python 3.12, Django 6                        |
| Database | PostgreSQL 17 (via Docker Compose locally)   |
| Planned  | Django REST Framework, full Docker Compose stack, Caddy, background worker and scheduler, VPN-only access |

## Repository layout

```
da-vinci-flow/
├── backend/            Django project
│   ├── davinciflow/    project settings, URLs, WSGI/ASGI
│   ├── core/           first Django app
│   ├── .env.example    template for local configuration
│   └── requirements.txt
├── frontend/           Next.js app (App Router)
├── docs/               project documentation and specifications
├── infra/caddy/        Caddyfile (HTTPS reverse proxy on the server)
├── infra/docker/       PostgreSQL first-start scripts
├── infra/systemd/      nightly backup timer for the server
├── scripts/            server scripts: deploy, rollback, backup, restore, checks
├── compose.yaml        all services (Caddy, Next.js, Django, PostgreSQL)
├── compose.local.yaml  development overlay: database port, optional full stack
├── compose.production.yaml  server overlay (docs/deployment/SERVER_SETUP.md)
├── .env.example        Compose settings: copy to .env
├── .githooks/          shared git hooks (pre-commit)
├── .github/            PR template
└── .gitmessage         commit message template
```

---

## Prerequisites

Install these before you start:

| Tool       | Version  | Check with          |
|------------|----------|---------------------|
| Git        | any recent | `git --version`   |
| Python     | 3.12+    | `python --version`  |
| Node.js    | 20.9+    | `node --version`    |
| Docker Desktop *(recommended)* or PostgreSQL 16+ | any recent / 16+ | `docker compose version` / `psql --version` |

> On Windows, run the commands below in **Git Bash** unless a PowerShell
> variant is given. The pre-commit hook is a shell script and needs Git Bash
> either way.

## Local setup

### 1. Clone and enable the git hooks

```bash
git clone https://github.com/sldimitrov/da-vinci-flow.git
cd da-vinci-flow
git config core.hooksPath .githooks
git config commit.template .gitmessage
```

The pre-commit hook lints the frontend and runs `manage.py check` on the
backend, but only for the parts you changed.

### 2. Set up the backend

```bash
cd backend
python -m venv venv
```

Activate the virtual environment:

```bash
# Windows (Git Bash)
source venv/Scripts/activate
# Windows (PowerShell)
venv\Scripts\Activate.ps1
# macOS / Linux
source venv/bin/activate
```

Install the dependencies and create your local config:

```bash
pip install -r requirements.txt
cp .env.example .env
```

Open `backend/.env` and fill in:

- `DJANGO_SECRET_KEY`: generate one with
  ```bash
  python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
  ```
  If the key contains a `$` or `#`, wrap it in single quotes.
- `POSTGRES_PASSWORD`: with Docker (next step), any password you like. With a
  local PostgreSQL install, that install's password (and the other
  `POSTGRES_*` values if they differ from the defaults).

`backend/.env` is git-ignored. **Never commit it.**

### 3. Start the database

**Option A: Docker (recommended).** From the repository root, copy the Compose
settings once:

```bash
cp .env.example .env
```

If you changed `POSTGRES_PORT` in `backend/.env`, set the same value in this
`.env` (it decides which local port the database container listens on). Then:

```bash
docker compose up -d
```

This starts PostgreSQL 17 using the `POSTGRES_*` values from `backend/.env`.
The root `.env` selects the development overlay (`compose.local.yaml`), so only
the database starts; the full stack (Caddy, Next.js, Django in containers) is
described in [the practice guide](docs/deployment/LOCAL_PRACTICE.md). On first start it also creates the `app`
schema that holds all application tables (see
[The `app` schema](#the-app-schema)). Data is kept in a Docker volume between
restarts.

| Task | Command (from the repository root) |
|---|---|
| Start the database | `docker compose up -d` |
| Check it's healthy | `docker compose ps` |
| Stop it (data is kept) | `docker compose down` |
| Delete all data and start fresh | `docker compose down -v` |
| Open a SQL shell | `docker compose exec db psql -U postgres -d da_vinci_flow`, then `SET search_path TO app;` so `\dt` lists the tables |

> **Set up before November 2026?** The database service was renamed from
> `postgres` to `db`. Create the root `.env` (above), then run
> `docker compose up -d --remove-orphans` once: it replaces the old container
> and keeps your data (same volume).

**Option B: local PostgreSQL install.** Make sure PostgreSQL is running, then
create an empty database and the `app` schema (from the repository root):

```bash
psql -U postgres -c "CREATE DATABASE da_vinci_flow;"
```
```bash
psql -U postgres -d da_vinci_flow -f infra/docker/postgres-initdb/01-create-app-schema.sql
```

#### The `app` schema

All application tables, including Django's `django_migrations`, live in a
PostgreSQL schema called `app`, not in the default `public` schema (spec 07
§2.1). Django connects with `search_path=app` but doesn't create the schema, so
[`infra/docker/postgres-initdb/01-create-app-schema.sql`](infra/docker/postgres-initdb/01-create-app-schema.sql)
does: Docker runs it on first start, CI runs it before migrating, and with a
local install you run it once yourself (above). It also adds the schema to
PostgreSQL's `template1`, so the fresh database Django creates for every test
run has it too.

> **Database created before October 2026?** If `migrate` stops with
> `shared.E001` or `InconsistentMigrationHistory`, the database predates the
> `app` schema or the custom user model. There's no real data yet, so reset it:
> `docker compose down -v`, `docker compose up -d`, then run step 4 again.

### 4. Run the backend

In `backend/` with the virtual environment active, apply the migrations and
create the first company and user. Use made-up values locally, never real
company or personal data. The command asks for the password:

```bash
python manage.py migrate
```
```bash
python manage.py bootstrap_admin --legal-name "Demo Training EOOD" --eik 999000111 --address "Test Street 1, Sofia" --currency EUR --email admin@example.test --full-name "Demo Admin"
```
```bash
python manage.py runserver
```

`bootstrap_admin` only works on an empty database; it replaces Django's
`createsuperuser`, because every user belongs to a company (spec 07 §4.2).
The first user gets the **ADMIN** and **ACCOUNTANT** roles. Database created
before roles existed? Run `python manage.py migrate`, then give your user its
roles:

```bash
python manage.py assign_roles admin@example.test ADMIN ACCOUNTANT
```

#### Roles and permissions

API endpoints check **permissions** (e.g. `COURSE_WRITE`), never role names; a
role is a bundle of permissions (spec 06 §4). The codes and the role table are
in [`backend/core/rbac.py`](backend/core/rbac.py). Calculating and approving
fees is ACCOUNTANT-only (separation of duties).

#### Audit trail

Every business change (create/update, status change, approval, login,
role change; spec 06 §10.1) records an **audit event**: who did what to which
record, when, with allowlisted before/after values. Call
`record_audit()` from [`backend/audit/services/record.py`](backend/audit/services/record.py)
inside the same `transaction.atomic()` as the change, never from signals.
The `audit_events` table is append-only: a database trigger refuses `UPDATE`
and `DELETE`. Never put passwords, ЕГН, IBANs or tokens in audit data; the
helper refuses them. Browse events in the admin under *Audit events*.

Backend: <http://localhost:8000>. Admin panel (on when `DJANGO_DEBUG=True`, or
with `DJANGO_ADMIN_ENABLED=True`): <http://localhost:8000/admin>, sign in with the email.
Only users with the **ADMIN** role can sign in there.
Users can't be added there yet (that comes with user management).

Health checks (no login needed):

| Endpoint | Meaning |
|---|---|
| <http://localhost:8000/api/v1/health/live> | The backend process is running (`200`). Doesn't check the database. |
| <http://localhost:8000/api/v1/health/ready> | The backend can serve requests: the database answers and all migrations are applied (`200`). Otherwise `503` with the failing check. |

### 5. Set up the frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Frontend: <http://localhost:3000>. The dashboard shows whether it can reach
the backend.

The browser only talks to Next.js: requests to `/api/*` are forwarded to
Django at `http://127.0.0.1:8000` (set `BACKEND_URL` to change it), so frontend
and API share one origin and login cookies work. Keep the backend running
(step 4) while you work on the frontend.

#### API types

The frontend never writes API types by hand. They're generated from
`backend/openapi/schema.yaml`, which is generated from the Django code. After
changing an API in the backend:

```bash
python manage.py spectacular --file openapi/schema.yaml --validate
```
```bash
npm --prefix frontend run api:generate
```

Commit both generated files; CI fails if either is out of date. Use the typed
hooks from `frontend/lib/api-client/client.ts` (TanStack Query), e.g.
`api.useQuery("get", "/api/v1/health/ready")`.

### 6. Verify

- [ ] `python manage.py check` reports no issues
- [ ] <http://localhost:8000/api/v1/health/ready> returns `"status": "ok"`
- [ ] You can log in at <http://localhost:8000/admin> with the email and password from `bootstrap_admin`
- [ ] <http://localhost:3000> shows the dashboard with "Бекенд: свързан" (backend connected)
- [ ] `npm --prefix frontend run lint` passes

If any step fails, see [Troubleshooting](#troubleshooting). If it's not listed
there, add it after you solve it.

---

## Environment variables

All backend configuration is read from `backend/.env` (see
`backend/.env.example`). Real environment variables override values in the file.

| Variable               | Required | Default         | Description                       |
|------------------------|----------|-----------------|-----------------------------------|
| `DJANGO_SECRET_KEY`    | yes      | —               | Django cryptographic signing key. With `DJANGO_DEBUG=False` it must be at least 50 characters and not a placeholder, or the backend refuses to start |
| `DJANGO_DEBUG`         | no       | `False`         | `True` for local development. Only `true/false`, `1/0`, `yes/no`, `on/off` are accepted |
| `DJANGO_ALLOWED_HOSTS` | no       | *(empty)*       | Comma-separated host names        |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | no | *(empty)*     | Comma-separated origins allowed to send changes, e.g. `http://localhost:3000` locally, `https://<host>` on a server |
| `DJANGO_ADMIN_ENABLED` | no       | same as `DJANGO_DEBUG` | Routes the Django admin at `/admin`. On the server it is reachable over the VPN, ADMIN role only ([ADR-0005](docs/adr/0005-production-admin-access.md)) |
| `SECURE_HSTS_SECONDS`  | no       | `0`             | HSTS max-age. Keep `0` until the server's HTTPS certificate is final |
| `GUNICORN_WORKERS`     | no       | `3`             | gunicorn worker processes (Docker image only) |
| `GUNICORN_TIMEOUT`     | no       | `60`            | Seconds before gunicorn restarts a worker stuck on one request (Docker image only) |
| `POSTGRES_DB`          | no       | `da_vinci_flow` | Database name                     |
| `POSTGRES_USER`        | no       | `postgres`      | Database user                     |
| `POSTGRES_PASSWORD`    | yes      | —               | Database password                 |
| `POSTGRES_HOST`        | no       | `127.0.0.1`     | Database host. Prefer `127.0.0.1` over `localhost`: on Windows `localhost` tries IPv6 first and every connection waits ~2 s |
| `POSTGRES_PORT`        | no       | `5432`          | Database port                     |
| `POSTGRES_CONN_MAX_AGE` | no     | `60`            | Seconds a database connection is reused between requests (`0` = reconnect every request) |
| `APP_ENV`              | no       | `development`   | Environment name written into every log line |
| `LOG_LEVEL`            | no       | `INFO`          | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `LOG_FORMAT`           | no       | `console` if `DJANGO_DEBUG=True`, else `json` | `console` (readable) or `json` (one JSON object per line) |

### Logs

Every backend log line carries the service, environment and a **request ID**.
Each request gets one `http.request.completed` line with method, route,
status code and duration. The response returns the same ID in the
`X-Request-ID` header (and API errors include it as `request_id`), so a
reported problem can be found in the logs. Passwords, tokens and raw URLs with
query strings are never logged.

## Common commands

| Task                         | Command (backend from `backend/`, venv active) |
|------------------------------|------------------------------------------------|
| Run backend                  | `python manage.py runserver`                   |
| Create migrations            | `python manage.py makemigrations`              |
| Apply migrations             | `python manage.py migrate`                     |
| Run backend tests            | `python manage.py test`                        |
| System check                 | `python manage.py check`                       |
| Give a user roles            | `python manage.py assign_roles <email> ADMIN ACCOUNTANT` |
| Set up the academy's real courses and lecturers on an empty DB (`--check` only checks the file; `--fresh` **deletes all local data** first, DEBUG only) | `python manage.py bootstrap_academy --file ../private/academy.json` ([format](backend/academy_setup/domain/setup_file.py)) |
| Load the demo data (DEBUG only, once per DB) | `python manage.py seed_demo` (then sign in as `demo@example.test`) |
| Run frontend                 | `npm --prefix frontend run dev`                |
| Lint frontend                | `npm --prefix frontend run lint`               |
| Production build (frontend)  | `npm --prefix frontend run build`              |
| Regenerate OpenAPI schema    | `python manage.py spectacular --file openapi/schema.yaml --validate` |
| Regenerate frontend API types | `npm --prefix frontend run api:generate`      |

---

## Troubleshooting

**`ImproperlyConfigured: Missing required environment variable ...`**
`backend/.env` is missing or incomplete. Copy `.env.example` to `.env` and fill
in the required values.

**`password authentication failed for user "postgres"`**
`POSTGRES_PASSWORD` in `backend/.env` doesn't match the database.
- *Docker:* the password is fixed when the database is first created. If you
  changed it afterwards, run `docker compose down -v` (deletes local data),
  then `docker compose up -d`.
- *Local install:* use your PostgreSQL user's password.
- *Both installed:* Django may be reaching your local PostgreSQL instead of the
  container on port 5432. See the next entry.

**`docker compose up` fails with "port is already allocated" / "address already in use"**
Another PostgreSQL (usually a local install) is using port 5432. Either stop it
(on Windows: the `postgresql-x64-*` service in *Services*), or set
`POSTGRES_PORT=5433` in both `backend/.env` and the root `.env`, and run
`docker compose up -d` again.

**`docker compose` says it can't find `backend/.env`**
Create it first: see [step 2](#2-set-up-the-backend).

**`docker compose up -d` builds images or starts Caddy/Next.js/Django**
The root `.env` is missing, so Compose uses `compose.yaml` without the
development overlay. Create it: see [step 3](#3-start-the-database).

**`(shared.E001) PostgreSQL schema "app" does not exist`**
The database has no `app` schema. With Docker, reset it (`docker compose down -v`,
then `docker compose up -d`). With a local install, run the schema script from
[step 3](#3-start-the-database).

**`database "da_vinci_flow" does not exist`**
Run [step 3](#3-start-the-database). With Docker the database is created
automatically.

**`connection refused` on port 5432**
The database isn't running. *Docker:* run `docker compose up -d` and check
`docker compose ps`. *Local install:* on Windows, start the
`postgresql-x64-*` service from *Services*.

**PowerShell: "running scripts is disabled on this system"**
Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use Git Bash.

**Pre-commit hook doesn't run**
Run `git config core.hooksPath .githooks` inside the repository.

---

## Documentation

- [`docs/README.md`](docs/README.md): documentation index. Start here to find
  which of specifications 01–19 (architecture, domain model, processes, API,
  security, testing, deployment and more) covers your task
- [`docs/deployment/SERVER_SETUP.md`](docs/deployment/SERVER_SETUP.md):
  installing and running the application on a server (production settings,
  admin access, backups)
- [`docs/deployment/LOCAL_PRACTICE.md`](docs/deployment/LOCAL_PRACTICE.md):
  running the full stack locally and rehearsing the server scripts
- [`AGENTS.md`](AGENTS.md): implementation rules for developers and AI coding
  assistants (`CLAUDE.md` points to it)
- [`CONTRIBUTING.md`](CONTRIBUTING.md): branching, commits, pull requests and
  the definition of done

## Project status

| Milestone | Scope                                     | State       |
|-----------|-------------------------------------------|-------------|
| M0        | Repository bootstrap                      | In progress |
| M1–M2     | Development foundation, secure core       | Planned     |
| M3–M4     | Process B (trainers, contracts, fees)     | Planned     |
| M5–M6     | Process A (payments), bank reconciliation | Planned     |
| M7        | Process C (reports, exports)              | Planned     |
| M8–M10    | Hardening, UAT, production                | Planned     |

## License

See [LICENSE](LICENSE).

