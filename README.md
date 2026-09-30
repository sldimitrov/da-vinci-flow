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
| Database | PostgreSQL                                   |
| Planned  | Django REST Framework, Docker Compose, Caddy, background worker and scheduler, VPN-only access |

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
| PostgreSQL | 16+      | `psql --version`    |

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

### 2. Create the database

Make sure PostgreSQL is running, then create an empty database:

```bash
psql -U postgres -c "CREATE DATABASE da_vinci_flow;"
```

### 3. Set up the backend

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
- `POSTGRES_PASSWORD`: your local PostgreSQL password (and the other
  `POSTGRES_*` values if they differ from the defaults).

`backend/.env` is git-ignored. **Never commit it.**

Apply the migrations, create an admin user and start the server:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Backend: <http://localhost:8000>. Admin panel: <http://localhost:8000/admin>.

### 4. Set up the frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Frontend: <http://localhost:3000>

### 5. Verify

- [ ] `python manage.py check` reports no issues
- [ ] You can log in at <http://localhost:8000/admin>
- [ ] <http://localhost:3000> shows the Next.js page
- [ ] `npm --prefix frontend run lint` passes

If any step fails, see [Troubleshooting](#troubleshooting). If it's not listed
there, add it after you solve it.

---

## Environment variables

All backend configuration is read from `backend/.env` (see
`backend/.env.example`). Real environment variables override values in the file.

| Variable               | Required | Default         | Description                       |
|------------------------|----------|-----------------|-----------------------------------|
| `DJANGO_SECRET_KEY`    | yes      | —               | Django cryptographic signing key  |
| `DJANGO_DEBUG`         | no       | `False`         | `True` for local development      |
| `DJANGO_ALLOWED_HOSTS` | no       | *(empty)*       | Comma-separated host names        |
| `POSTGRES_DB`          | no       | `da_vinci_flow` | Database name                     |
| `POSTGRES_USER`        | no       | `postgres`      | Database user                     |
| `POSTGRES_PASSWORD`    | yes      | —               | Database password                 |
| `POSTGRES_HOST`        | no       | `localhost`     | Database host                     |
| `POSTGRES_PORT`        | no       | `5432`          | Database port                     |

## Common commands

| Task                         | Command (backend from `backend/`, venv active) |
|------------------------------|------------------------------------------------|
| Run backend                  | `python manage.py runserver`                   |
| Create migrations            | `python manage.py makemigrations`              |
| Apply migrations             | `python manage.py migrate`                     |
| Run backend tests            | `python manage.py test`                        |
| System check                 | `python manage.py check`                       |
| Run frontend                 | `npm --prefix frontend run dev`                |
| Lint frontend                | `npm --prefix frontend run lint`               |
| Production build (frontend)  | `npm --prefix frontend run build`              |

---

## Troubleshooting

**`ImproperlyConfigured: Missing required environment variable ...`**
`backend/.env` is missing or incomplete. Copy `.env.example` to `.env` and fill
in the required values.

**`password authentication failed for user "postgres"`**
`POSTGRES_PASSWORD` in `backend/.env` doesn't match your local PostgreSQL user.

**`database "da_vinci_flow" does not exist`**
Run step 2 ([Create the database](#2-create-the-database)).

**`connection refused` on port 5432**
PostgreSQL isn't running. On Windows, start the `postgresql-x64-*` service
from *Services*.

**PowerShell: "running scripts is disabled on this system"**
Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use Git Bash.

**Pre-commit hook doesn't run**
Run `git config core.hooksPath .githooks` inside the repository.

---

## Documentation

- [`docs/README.md`](docs/README.md): documentation index. Start here to find
  which of specifications 01–19 (architecture, domain model, processes, API,
  security, testing, deployment and more) covers your task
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
