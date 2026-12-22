# Running Da Vinci Flow on a server

This guide is for installing the application on a separate machine (the shared test server) so that
people in other locations can use it through a browser. It grows with each step of the deployment work
([execution plan](../exec-plans/active/SERVER_DEPLOYMENT.md)). What to ask the server's administrators
for is in [SERVER_HANDOVER.md](SERVER_HANDOVER.md). To practise all of this on your own machine first,
see [LOCAL_PRACTICE.md](LOCAL_PRACTICE.md). The software a server needs is listed in
[SOFTWARE_REQUIREMENTS.md](SOFTWARE_REQUIREMENTS.md).

> **The server holds real data, so it is production.** `DJANGO_DEBUG` is always `False` there, secrets
> never go into Git, and the database, Django and Next.js ports are never published to the network
> (spec 09, spec 16).

---

## 1. How it fits together

```
Browser ──HTTPS──▶ Caddy ──/api/*, /admin──▶ Django (gunicorn) ──▶ PostgreSQL
                         └──other──────────▶ Next.js
Developer ──SSH tunnel──▶ Django /admin (also on 127.0.0.1:8000 on the server)
```

| Part | Runs as | Status |
|---|---|---|
| Django API | gunicorn in a Docker container | image ready ([§3](#3-the-docker-images)) |
| Next.js UI | Node in a Docker container | image ready ([§3](#3-the-docker-images)) |
| Caddy (HTTPS, routing) | Docker container | ready ([§4](#4-the-compose-stack)) |
| PostgreSQL 17 | Docker container | ready ([§4](#4-the-compose-stack)) |
| Deploy, backup, restore scripts | shell scripts on the server (`scripts/`) | ready ([§5](#5-first-start-on-the-server), [§7](#7-backups-and-restore), [§8](#8-updating-to-a-new-version)) |

## 2. Django production configuration

Django reads its configuration from environment variables (on the server: an env file that is not in
Git). The full list is in the [root README](../../README.md#environment-variables). Values that differ
from local development:

| Variable | Server value | Why |
|---|---|---|
| `DJANGO_DEBUG` | `False` | Debug pages leak code and data. Accepts only `true/false`, `1/0`, `yes/no`, `on/off`; a typo stops startup |
| `DJANGO_SECRET_KEY` | generated, ≥ 50 characters | Signs session cookies. With debug off, a placeholder (`change-me`), a `django-insecure-…` key or a short key **stops startup** |
| `DJANGO_ALLOWED_HOSTS` | the server's host name | Django refuses requests for any other host |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://<host name>` | Browsers may only send changes from this origin |
| `DJANGO_ADMIN_ENABLED` | `True` (while needed) | Turns on `/admin`; see [§6](#6-admin-access-and-fixing-data) |
| `SECURE_HSTS_SECONDS` | `0` until the certificate is final | HSTS makes browsers refuse plain HTTP for that long; a certificate mistake would lock everyone out |
| `APP_ENV` | `production` | Written into every log line |
| `LOG_FORMAT` | `json` | One JSON object per log line |

Generate a secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

What the settings do for a server (all in `backend/davinciflow/settings.py`):

- **gunicorn** serves Django instead of `runserver` (gunicorn runs on Linux only, so locally on Windows
  you keep using `runserver`).
- **WhiteNoise** serves the admin's CSS/JS from `backend/staticfiles/`, filled by
  `python manage.py collectstatic` (done when the image is built).
- **HTTPS behind Caddy:** Caddy terminates HTTPS and sends `X-Forwarded-Proto: https`; Django trusts it
  (`SECURE_PROXY_SSL_HEADER`), so the Secure session and CSRF cookies work. Caddy, not Django, redirects
  HTTP to HTTPS. This is only safe because Django's port is never published to the network.
- **Security headers:** `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`,
  `X-Frame-Options: DENY`.

Check a server configuration before starting it:

```bash
python manage.py check --deploy
```

Two warnings are expected and intentional: `security.W004` (HSTS off, see above) and `security.W008`
(Caddy does the HTTP→HTTPS redirect).

## 3. The Docker images

There are two application images, both built from this repository. CI builds both on every push and
checks that neither runs as root.

### Backend (`api`)

[`backend/Dockerfile`](../../backend/Dockerfile) builds one image for the Django API:

- Python pinned to an exact release (`python:3.12.16-slim-trixie`); dependencies from
  `backend/requirements.txt` installed in a separate build stage.
- Runs as the unprivileged user `app` (uid 10001); the code is read-only for it.
- `collectstatic` runs at build time, so the admin's CSS/JS is inside the image.
- No configuration or secrets inside: `backend/.dockerignore` keeps `.env`, `venv/` and caches out.
  Everything comes from environment variables at runtime.
- Starts gunicorn with [`backend/gunicorn.conf.py`](../../backend/gunicorn.conf.py) on port 8000
  (`GUNICORN_WORKERS`, default 3; `GUNICORN_TIMEOUT`, default 60 s).
- Docker's health check calls `/api/v1/health/live` (process alive, no database), so a database
  outage doesn't restart the API. Migrations are **not** run on start; deploys run them as a one-off
  command (spec 16 §14).

Build it (from the repository root):

```bash
docker build -t da-vinci-flow-api --build-arg GIT_SHA=$(git rev-parse HEAD) backend
```

Normally Compose builds and runs it ([§4](#4-the-compose-stack)); one-off commands use the same image,
e.g. `docker compose run --rm api python manage.py migrate`.

### Frontend (`web`)

[`frontend/Dockerfile`](../../frontend/Dockerfile) builds the Next.js user interface:

- Node pinned to an exact release (`node:22.23.5-alpine3.24`); `npm ci` from `package-lock.json`.
- Uses Next.js **standalone output** (`output: "standalone"` in `frontend/next.config.ts`): the image
  contains only the small server Next.js generates and the files it needs, not `node_modules`.
- Runs as the unprivileged user `node`; files are read-only for it. Listens on port 3000.
- Docker's health check requests `/` (anything below 500 = alive).
- **Some values are fixed when the image is built**, because Next.js reads them at build time.
  Changing them means rebuilding the image:

  | Build argument | Default | Effect |
  |---|---|---|
  | `APP_ENV` | `production` | Sets `NEXT_PUBLIC_APP_ENV`: `staging` shows a staging banner; anything but `production` shows the build status |
  | `BACKEND_URL` | `http://api:8000` | Where Next.js forwards `/api/*` if a request reaches it instead of going through Caddy |

Build it (from the repository root):

```bash
docker build -t da-vinci-flow-web --build-arg GIT_SHA=$(git rev-parse HEAD) frontend
```

Compose builds it together with the API ([§4](#4-the-compose-stack)). Without Caddy in front, signing in
does not work with debug off: the session cookie is HTTPS-only.

## 4. The Compose stack

All four containers are described once, in [`compose.yaml`](../../compose.yaml), and an overlay adds
what differs per machine (spec 16 §9):

| File | Used on | Adds |
|---|---|---|
| `compose.yaml` | everywhere | the services, networks, volumes and health checks |
| `compose.local.yaml` | developer machines | database port on `127.0.0.1`; Caddy/web/api only with `--profile stack` |
| `compose.production.yaml` | the server | `restart: unless-stopped`, memory limits, log rotation, the admin tunnel port |

Which overlay is used is set by `COMPOSE_FILE` in the root **`.env`** (copy
[`.env.example`](../../.env.example)), so a plain `docker compose …` always does the right thing on
that machine. Check what will actually run with `docker compose config`.

**Two settings files, on the server too:**

| File | Holds | Secrets? |
|---|---|---|
| `.env` (repository root) | Compose settings: overlay, `SITE_ADDRESS`, `CADDY_BIND_ADDRESS`, ports | no |
| `backend/.env` (or the file `APP_ENV_FILE` points to) | Django and PostgreSQL settings (§2) | yes: `chmod 600` |

Both are git-ignored. The `api` and `db` containers read the second one, so Django and PostgreSQL
always agree on the database name, user and password.

**Who talks to whom:**

```
                       edge_net                      app_net (internal)
Browser ─HTTPS─▶ caddy ─────────▶ web :3000
                       └────────▶ api :8000 ─────────────────▶ db :5432
Developer ─SSH tunnel─▶ 127.0.0.1:8000 (api, server only)
```

- **Only Caddy is published**, on `CADDY_BIND_ADDRESS` (default `127.0.0.1`, i.e. nothing reaches it
  from the network until you choose an address). Set it to the address the testers use (VPN or
  university network); never `0.0.0.0` without a firewall (spec 16 §4).
- The database is on `app_net`, which has no route outside Docker; on the server its port is not
  published at all. Use `docker compose exec db psql …` on the server.
- The Django port is published only on the server's own `127.0.0.1`, for the admin tunnel (§6).

**Caddy** ([`infra/caddy/Caddyfile`](../../infra/caddy/Caddyfile)) serves `https://SITE_ADDRESS`:

| Path | Goes to |
|---|---|
| `/api/*` | Django |
| `/admin`, `/admin/*`, `/static/*` | Django: the admin, if `DJANGO_ADMIN_ENABLED` is on, otherwise 404 (ADR-0005) |
| everything else | Next.js |

It uses `tls internal`: Caddy creates its own certificate authority and certificate. Browsers warn
("connection is not private") until that authority's root certificate is installed on the device.
Get the file from the server with

```bash
docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./da-vinci-flow-root.crt
```

and install it as a trusted root on each tester's machine (Windows: double-click → *Install
Certificate* → *Local Machine* → *Trusted Root Certification Authorities*). Its private key lives in
the `caddy-data` volume: keep that volume, or every device needs the new certificate again.

**Try the whole stack on your own machine** (production-like, at <https://localhost>; uses your
`backend/.env`, so debug stays on):

```bash
docker compose --profile stack up -d --build
docker compose run --rm api python manage.py migrate
```

Stop it with `docker compose --profile stack down` (data is kept).

## 5. First start on the server

What you need: a Linux server (Ubuntu/Debian; at least 2 CPU, 4 GB RAM, 20 GB disk), SSH access, and
a way for testers to reach it (see the [open questions](../exec-plans/active/SERVER_DEPLOYMENT.md)).
All commands run **on the server**.

**1. Install Docker** (Engine + Compose plugin, from Docker's own repository:
<https://docs.docker.com/engine/install/>). Then create a user for the application that may use
Docker, and the folders (layout from spec 16 §25):

```bash
sudo adduser --disabled-password dvf
sudo usermod -aG docker dvf
sudo mkdir -p /srv/da-vinci-flow && sudo chown dvf: /srv/da-vinci-flow
sudo -iu dvf          # everything below as this user
```

If Docker Hub refuses downloads ("pull rate limit"), sign in with a free account: `docker login`.

**2. Get the code:**

```bash
git clone <repository URL> /srv/da-vinci-flow/deploy
cd /srv/da-vinci-flow/deploy
```

**3. Create the two settings files** (§4):

```bash
cp .env.example .env
cp backend/.env.example backend/.env
chmod 600 backend/.env
```

- In `.env`: switch `COMPOSE_FILE` to the server line, and set `SITE_ADDRESS` (host name or IP
  testers type) and `CADDY_BIND_ADDRESS` (the address they reach).
- In `backend/.env`: the production values from §2. `DJANGO_ALLOWED_HOSTS` must contain the
  `SITE_ADDRESS` **and `localhost`** (for the admin tunnel); `DJANGO_CSRF_TRUSTED_ORIGINS=https://<SITE_ADDRESS>`.
  Pick a long random `POSTGRES_PASSWORD`; it is fixed when the database is first created.

**4. Deploy** (builds the images, creates the database, migrates, starts, smoke-tests):

```bash
scripts/deploy.sh
```

**5. Create the company and the first user** (an ADMIN). Use the real company details here; the
password is asked for and not shown:

```bash
docker compose exec api python manage.py bootstrap_admin --legal-name "<name>" --eik <ЕИК> \
  --address "<address>" --currency EUR --email <email> --full-name "<name>"
```

For the academy itself use `scripts/reset_db.sh` instead: it also creates the courses, lecturers and
testers (see "Start fresh" in §7).

**6. Turn on nightly backups** (§7), then hand testers the URL `https://<SITE_ADDRESS>` and Caddy's root
certificate (§4).

### What the scripts check

| Script | Does |
|---|---|
| `scripts/preflight.sh` | production overlay selected; `backend/.env` is `chmod 600` and has debug off; Compose config renders (lists the published ports); 2 GB free for backups |
| `scripts/smoke.sh` | through Caddy, with its certificate verified: `/api/v1/health/ready` ok, `/api/v1/auth/me` 401, `/` 200, `/admin/` 302 (admin on) or 404 (admin off) |

Both run inside `deploy.sh` and can be run on their own.

## 6. Admin access and fixing data

Decided in [ADR-0005](../adr/0005-production-admin-access.md) (an exception to spec 09 and ADR-0001 §9).

**Who can sign in to `/admin`:** only when `DJANGO_ADMIN_ENABLED=True` (locally it follows
`DJANGO_DEBUG`), and only **active users with the ADMIN role**. Accountants, users without roles and
locked/disabled users are refused, locally too. Give someone the role with:

```bash
python manage.py assign_roles <email> ADMIN                           # locally
docker compose exec api python manage.py assign_roles <email> ADMIN   # on the server
```

**How it is reached on the server:** at `https://<SITE_ADDRESS>/admin/` for anyone on the VPN; only
ADMIN-role users can sign in. The admin sign-in has no lockout, so give ADMIN users strong passwords
(ADR-0005). The SSH tunnel still works as a fallback (Django also listens on the server's
`127.0.0.1:8000`):

```bash
ssh -L 8001:127.0.0.1:8000 <user>@<server>   # run on your own machine, not on the server
```

then open <http://localhost:8001/admin> (server port set by `ADMIN_TUNNEL_PORT` in the root `.env`,
published by `compose.production.yaml`; `localhost` must be in `DJANGO_ALLOWED_HOSTS`).

**Shell and SQL on the server** (after `cd /srv/da-vinci-flow/deploy`):

```bash
docker compose exec api python manage.py shell     # Django shell
docker compose exec db psql -U postgres -d da_vinci_flow   # SQL; then SET search_path TO app;
```

**Rules for data fixes:**

1. Take a database backup first: `scripts/backup_db.sh` (§7). If the fix goes wrong, restore it.
2. Prefer the application screens; use the admin to correct mistakes the app has no screen for (company,
   users, courses, participants, payers, enrollments, trainers, assignments). Those edits are in the
   audit trail.
3. `manage.py shell` and SQL bypass the service commands, so **no audit event is written**: last resort.
   Note what you changed and why.
4. Never edit approved calculations, payments, finalized documents or audit events directly: they are
   meant to change only through revisions/reversals (AGENTS.md rule 4).

## 7. Backups and restore

The database is the only data to back up: the application stores no files yet (generated documents are
created on request). Code and configuration come from Git; the two `.env` files are not in Git, so
**keep a copy of them somewhere safe** (a password manager): without `backend/.env` the backups still
restore, but you would need a new secret key (everyone signs in again).

**Make a backup** (also done automatically before every deploy):

```bash
scripts/backup_db.sh
```

It writes `BACKUP_DIR/db-<UTC time>.dump` (default `/srv/da-vinci-flow/backups`, owner-only), checks
that `pg_restore` can read it back and that it contains the application's tables, stores a `.sha256`
checksum, and records the time in `BACKUP_DIR/last_success`. Then it deletes backups older than
`BACKUP_RETENTION_DAYS` (14), always keeping the newest `BACKUP_KEEP_MIN` (7). Settings are in the root
`.env`.

**Every night at 02:00** with the systemd timer in [`infra/systemd/`](../../infra/systemd/) (runs on the
host, independent of the application, spec 17 §8):

```bash
sudo cp infra/systemd/da-vinci-flow-backup.* /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now da-vinci-flow-backup.timer
systemctl list-timers da-vinci-flow-backup.timer     # next run
journalctl -u da-vinci-flow-backup.service           # what the last runs printed
```

(Edit `User=` and the paths in the `.service` file first if you didn't use `dvf` and
`/srv/da-vinci-flow/deploy`.)

**Restore a backup:**

```bash
scripts/restore_db.sh /srv/da-vinci-flow/backups/db-20261126T020000Z.dump
```

It never overwrites the live database. It checks the checksum, restores into a **new** database, and
only if that worked stops the application for a few seconds, swaps the databases and starts it again.
The replaced database is kept as `da_vinci_flow_before_<time>`; once you're sure, drop it:
`docker compose exec db dropdb -U postgres da_vinci_flow_before_<time>`. Migrations are not run: if the
backup is older than the code, deploy the matching version (§8) or run them deliberately.

**Start fresh** (a new database with only the academy's company, testers, 17 courses, lecturers and
their assignments):

```bash
scripts/reset_db.sh ~/dvf/data/private/academy.json
```

Deploy the code first. The script checks the file, asks for confirmation and for the testers' first
password, makes a backup, builds the **new** database and only then swaps it in. The old one is kept as
`da_vinci_flow_before_<time>`. **Everything entered so far, accounts included, is only in that old copy.**

The setup file holds real people's data: it is never in Git, and on the server only you may read it
(`chmod 600`). Its format is described in `backend/academy_setup/domain/setup_file.py`. ЕГН and IBAN can
be left out and filled in later in the app; until then no contract can be prepared for that lecturer.

> **Limits of this first setup (spec 17 asks for more).** One backup a night means up to a day of
> changes can be lost (spec 17 wants ≤ 15 minutes, with WAL archiving). The backups are on the same
> server: if the server's disk is lost, so are they. An encrypted copy in another place is needed:
> either the administrators' own server backup includes `BACKUP_DIR`, or a script copies each dump,
> encrypted, to storage they provide. Don't copy dumps to personal laptops: they contain personal
> data, and spec 17 §4.1 rules that out as a backup strategy.

Try a restore now and then (spec 17 §16): a backup only counts once it has been restored.

## 8. Updating to a new version

```bash
cd /srv/da-vinci-flow/deploy
git pull
scripts/deploy.sh
```

`deploy.sh` stops if the checkout has local changes (what runs must match a commit). In order, it:

1. runs `preflight.sh`;
2. builds the images, tagged with the commit (e.g. `da-vinci-flow-api:ae6611d0df77`);
3. backs up the database;
4. runs the migrations **with the new image**; if they fail it stops, and the old version keeps
   running;
5. points the `current` tag at the new images and recreates the containers (a few seconds offline);
6. runs `smoke.sh`;
7. records the commit, user and image IDs in `/srv/da-vinci-flow/deployments.log`.

**If a migration fails:** don't just run the deploy again. Read the error. Then either fix it in the code
and deploy again, or restore the backup from step 3 (§7).

**Go back to an earlier version:**

```bash
scripts/rollback.sh            # lists the versions on this server
scripts/rollback.sh <tag>
```

This switches only the application; the database stays as it is. That is fine when the newer version
added no migrations, or only ones the older code ignores. If it changed tables the old code relies on,
restore the backup taken before that deploy (§7) and then roll back. Migrations are never reversed
automatically (spec 16 §18).

Old images pile up; remove ones you no longer need with `docker image rm da-vinci-flow-api:<tag>
da-vinci-flow-web:<tag>`.

## 9. Troubleshooting

**`ImproperlyConfigured: DJANGO_SECRET_KEY is a placeholder or shorter than 50 characters`**
Debug is off and the key is weak. Generate one (command in [§2](#2-django-production-configuration)).

**`ImproperlyConfigured: Environment variable DJANGO_DEBUG must be one of …`**
A typo in a true/false variable (`DJANGO_DEBUG`, `DJANGO_ADMIN_ENABLED`). Use `True` or `False`.

**`/admin` says the account has no access / keeps showing the login page**
The user lacks the ADMIN role (`assign_roles`, [§6](#6-admin-access-and-fixing-data)) or
`DJANGO_ADMIN_ENABLED` is off.

**`scripts/…: Permission denied` or `bash\r: No such file or directory`**
The scripts lost their executable bit or got Windows line endings. On the server: `chmod +x scripts/*.sh`;
line endings are fixed by `.gitattributes`, so re-clone if they are wrong.

**`preflight` says `backend/.env is readable by others`**
`chmod 600 backend/.env`.

**`smoke test failed` right after a deploy**
`docker compose ps` (which service is unhealthy?) and `docker compose logs --tail 100 api web caddy`.
`/api/v1/health/ready` failing usually means a database or settings problem; `DisallowedHost` in the
api log means `SITE_ADDRESS` is missing from `DJANGO_ALLOWED_HOSTS`.

**`password authentication failed for user "postgres"` (deploy stops before or at the migrations)**
PostgreSQL sets its password only once, when the database volume is first created. Changing
`POSTGRES_PASSWORD` in `backend/.env` afterwards doesn't change the database's password. Put the
original value back. On a server with real data, never delete the volume. Only on a throwaway copy
(the rehearsal) is `docker compose down -v` an option: it deletes the database.

**The browser says "connection is not private"**
Caddy's root certificate isn't installed on that device (§4).

**Admin page has no styling with debug off**
Static files weren't collected: `python manage.py collectstatic --noinput`.
