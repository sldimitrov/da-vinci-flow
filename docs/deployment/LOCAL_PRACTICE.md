# Practising the server setup on your own machine

The goal: run every command and script from the [server guide](SERVER_SETUP.md) on your laptop first,
so nothing on the real server is new. Use made-up data only.

There are three ways to run the app locally. They build on each other:

| | Way | What runs where | Open in the browser | Use it for |
|---|---|---|---|---|
| **A** | Development | database in Docker; Django and Next.js on Windows | <http://localhost:3000> | everyday coding |
| **B** | Full stack | all four containers (Caddy, Next.js, Django, database) | <https://localhost> | seeing the production setup |
| **C** | Rehearsal server | a second, separate copy in Linux (WSL), run with the server scripts | <https://localhost:8443> | practising `deploy`, `backup`, `restore`, `rollback` |

A and B share your development database. C has its own database, so you can break it freely.

**The picture to keep in mind:**

```
Browser ──HTTPS──▶ caddy ──▶ web   (Next.js screens)
                        └──▶ api   (Django) ──▶ db (PostgreSQL)
```

Caddy is the doorman: the only container you talk to. The others are reachable only from inside
Docker.

---

## A. Development (what `docker compose up -d` does)

`docker compose up -d` starts **only the database**. That's on purpose: Django and Next.js run on
Windows so you get hot reload. After it, start the two apps as before (root [README](../../README.md),
steps 4–5):

```powershell
docker compose up -d
```

Terminal 1, the backend (works in Windows PowerShell without activating the virtual environment):

```powershell
cd D:\repos\da-vinci-flow\backend
```
```powershell
.\venv\Scripts\python.exe manage.py runserver
```

Terminal 2, the frontend (`npm.cmd` instead of `npm` works even when PowerShell blocks scripts):

```powershell
cd D:\repos\da-vinci-flow\frontend
```
```powershell
npm.cmd run dev
```

> **"running scripts is disabled on this system"** comes from PowerShell's script policy, which blocks
> `Activate.ps1` and `npm`. Either use the commands above, or allow local scripts once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. Windows PowerShell 5.1 also doesn't know
> `&&`: run commands one at a time, or separate them with `;`.

Then open **<http://localhost:3000>** and sign in with your development user.

| Task | Command |
|---|---|
| Is the database running? | `docker compose ps` |
| Stop it (data is kept) | `docker compose down` |
| Its log | `docker compose logs db` |
| SQL shell | `docker compose exec db psql -U postgres -d da_vinci_flow` |

**One time only**, because the database service was renamed from `postgres` to `db` (your data stays):

```powershell
docker compose up -d --remove-orphans
```

How does Compose know to start only the database? The root `.env` says
`COMPOSE_FILE=compose.yaml:compose.local.yaml`, and `compose.local.yaml` puts the other three services
in a "profile" called `stack` that only starts when you ask for it (B).

---

## B. The full stack on your laptop

The same four containers as on the server, using your development database and `backend/.env`. Stop
`runserver` and `npm run dev` first if you like; they don't conflict, but you'll be looking at B, not A.

```powershell
docker compose --profile stack up -d --build
```

`--build` builds the Django and Next.js images. That takes a few minutes the first time and is faster
after.

Then open **<https://localhost>**. The browser warns that the connection is not private. That is
expected: Caddy made its own certificate and your browser doesn't know Caddy's certificate authority
yet. Click *Advanced → Continue*, or install the certificate properly (see
[SERVER_SETUP §4](SERVER_SETUP.md#4-the-compose-stack), the same steps as testers will follow). Sign in
with your development user.

| Task | Command |
|---|---|
| Status of all four (look for `healthy`) | `docker compose --profile stack ps` |
| Logs of one service, following | `docker compose logs -f api` (or `web`, `caddy`, `db`) |
| Run a Django command in the container | `docker compose exec api python manage.py showmigrations` |
| Django shell in the container | `docker compose exec api python manage.py shell` |
| Rebuild after code changes | `docker compose --profile stack up -d --build` |
| Stop everything (data kept) | `docker compose --profile stack down` |

Things to try:
- <https://localhost/admin/> gives **404** here: Caddy passes `/admin` to Django, but in B
  `DJANGO_ADMIN_ENABLED` is off. (In C it is on, so the admin opens through Caddy and the "tunnel" port.)
- `docker compose --profile stack ps` shows that only Caddy has a published port.

Differences from the server: B uses `backend/.env` with debug on, and nothing restarts by itself.

---

## C. A rehearsal server (practise the scripts)

The scripts (`scripts/*.sh`) are written for Linux. On Windows you run them in **WSL** (Linux inside
Windows; you already have Ubuntu installed). The rehearsal is a **separate clone** of the repository
with its own settings, database and backups, set up exactly as on the server. Your development
database is not touched.

> **Where to type the commands in part C:** in the **Ubuntu** terminal (Start menu → *Ubuntu*), inside
> `~/dvf-rehearsal`, the separate copy made in C2. **Not** in Windows PowerShell and not in
> `D:\repos\da-vinci-flow`. PowerShell doesn't know Linux commands like `chmod`, `cp` with these
> options, `nano` or `scripts/deploy.sh`, and the scripts must not run against your development
> folder. The only exceptions are the two Windows steps marked *(PowerShell)* below.

### C1. One-time preparation

1. **Let Ubuntu use Docker Desktop** *(Docker Desktop window)*. In Docker Desktop: *Settings → Resources → WSL integration →*
   turn on **Ubuntu** → *Apply & restart*. Check in an Ubuntu terminal (Start menu → Ubuntu):
   ```bash
   docker compose version
   ```
2. **Commit your work** *(PowerShell, in `D:\repos\da-vinci-flow`)*. The rehearsal clones from your repository, so it sees only **committed**
   code, exactly like the server. `deploy.sh` also refuses to run with uncommitted changes. When you
   commit the scripts, make them executable:
   ```powershell
   git add --chmod=+x scripts/*.sh
   ```

### C2. Set up the rehearsal (like SERVER_SETUP §5, steps 2–3)

In the **Ubuntu** terminal:

```bash
git config --global --add safe.directory /mnt/d/repos/da-vinci-flow   # Git trusts the Windows folder
git clone /mnt/d/repos/da-vinci-flow ~/dvf-rehearsal
cd ~/dvf-rehearsal
git switch <your branch>     # only if the work isn't on main yet
cp .env.example .env
cp backend/.env.example backend/.env
chmod 600 backend/.env
```

Edit the root `.env` (`nano .env`; save with Ctrl+O, Enter, exit with Ctrl+X). Set these lines:

```bash
# A different project name, so it never touches your development database.
COMPOSE_PROJECT_NAME=dvf-rehearsal
COMPOSE_PATH_SEPARATOR=:
COMPOSE_FILE=compose.yaml:compose.production.yaml
SITE_ADDRESS=localhost
CADDY_BIND_ADDRESS=127.0.0.1
# Ports that don't clash with B (443) and runserver (8000).
CADDY_HTTPS_PORT=8443
ADMIN_TUNNEL_PORT=8010
# Instead of /srv/da-vinci-flow, which needs sudo.
BACKUP_DIR=/home/<your Ubuntu user>/dvf-rehearsal-data/backups
STATE_DIR=/home/<your Ubuntu user>/dvf-rehearsal-data
```

> **Don't skip `COMPOSE_PROJECT_NAME`.** Without it the rehearsal uses the same Docker project name
> as your development setup, and therefore the same database volume.

Generate two random values:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

Run it twice. Then edit `backend/.env` (`nano backend/.env`) to the server-style values:

```bash
DJANGO_SECRET_KEY=<first value>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=https://localhost:8443
DJANGO_ADMIN_ENABLED=True
POSTGRES_DB=da_vinci_flow
POSTGRES_USER=postgres
POSTGRES_PASSWORD=<second value>
APP_ENV=production
LOG_FORMAT=json
```

(Leave the other lines as they are.)

### C3. Exercises, in the order you'd do them on the server

All in the Ubuntu terminal, after `cd ~/dvf-rehearsal`. Run each one, then read what it printed: every line starts with a time and says what it did.

**1. Check the setup**

```bash
scripts/preflight.sh
```

Every line should say `ok:`. To see it catch a mistake, try `chmod 644 backend/.env`, run it again,
then `chmod 600 backend/.env`.

**2. First deploy**

```bash
scripts/deploy.sh
```

It builds the images (a few minutes), starts the database, runs all migrations and starts the
containers. It ends with four `ok:` smoke-test lines and `deployed <tag>`. There's no backup this time,
because the database is empty.

**3. Create the company and first user (made-up values)**

```bash
docker compose exec api python manage.py bootstrap_admin --legal-name "Practice Ltd" --eik 000000000 \
  --address "Test street 1" --currency EUR --email admin@example.test --full-name "Practice Admin"
```

It asks for a password.

**4. Use it.** Open <https://localhost:8443> in your Windows browser, accept the certificate warning and
sign in. Create a course or two so there's data to back up.

**5. The admin, as through the SSH tunnel.** Open <http://localhost:8010/admin/> and sign in with the
same user (it has the ADMIN role). On the server you'd first run `ssh -L 8000:127.0.0.1:8000 …`; here
port 8010 is already on your machine. <https://localhost:8443/admin/> opens the same admin through Caddy,
the way people on the VPN reach it on the server.

**6. Back up**

```bash
scripts/backup_db.sh
ls -l ~/dvf-rehearsal-data/backups
```

You'll see `db-<time>.dump`, its `.sha256` checksum and `last_success`.

**7. Break something, then restore.** Change or delete something in the app (e.g. rename a course).
Then restore the backup from step 6:

```bash
scripts/restore_db.sh ~/dvf-rehearsal-data/backups/db-<time>.dump
```

Type `restore` when asked. Reload the browser and the change is gone. You may have to sign in again
(sessions live in the database too). The replaced database is kept; list the databases with:

```bash
docker compose exec db psql -U postgres -l
```

**8. Deploy a new version.** Make any small committed change on Windows (or use your next real commit),
then in Ubuntu:

```bash
git pull        # fetches new commits of the same branch from D:\repos\da-vinci-flow
scripts/deploy.sh
```

This time it backs up first, then migrates and switches. The record is in
`~/dvf-rehearsal-data/deployments.log`.

**9. Roll back**

```bash
scripts/rollback.sh
```

That lists the versions. Then:

```bash
scripts/rollback.sh <older tag>
```

Type `rollback` when asked.

**10. Look around**, as you would on the server:

| Task | Command |
|---|---|
| What's running, healthy? | `docker compose ps` |
| Logs | `docker compose logs --tail 50 api` |
| Django shell | `docker compose exec api python manage.py shell` |
| SQL shell | `docker compose exec db psql -U postgres -d da_vinci_flow`, then `SET search_path TO app;` |
| The full configuration Compose uses | `docker compose config` |

### C4. Clean up

From `~/dvf-rehearsal` **only**:

```bash
docker compose down -v                  # removes the rehearsal containers and its database volume
rm -rf ~/dvf-rehearsal-data
```

`-v` deletes the database. Run it in the rehearsal folder, never in `D:\repos\da-vinci-flow`, where it
would delete your development data.

---

## When something doesn't work

| Symptom | Likely cause |
|---|---|
| `runserver`: `connection to server at "127.0.0.1", port 5433 failed`, and `docker compose ps` shows `db … 5432/tcp` without `127.0.0.1:5433->` | the containers were started without `compose.local.yaml` (e.g. with `-f compose.yaml` or from Docker Desktop), so the port isn't published. Fix (data is kept): `docker compose --profile stack down`, then `docker compose up -d` |
| Next.js: `Failed to proxy http://127.0.0.1:8000/api/v1/…  ECONNREFUSED` | Django (`runserver`) isn't running, usually because of the line above |
| `error while removing network … has active endpoints` | same cause: some containers belong to the other setup. `docker compose --profile stack down`, then start again |
| `chmod : The term 'chmod' is not recognized` (or the same for `scripts/…`, `nano`) | you're in Windows PowerShell: part C runs in the Ubuntu terminal |
| `docker: command not found` in Ubuntu | WSL integration is off (C1, step 1) |
| `scripts/deploy.sh: Permission denied` | the scripts were committed without the executable bit: run `bash scripts/deploy.sh`, and commit with `git add --chmod=+x scripts/*.sh` |
| `the checkout has local changes` | something in `~/dvf-rehearsal` was edited (other than the two `.env` files, which Git ignores): `git status` |
| `port is already allocated` | another setup uses the port: stop B (`docker compose --profile stack down` on Windows) or change `CADDY_HTTPS_PORT` |
| Smoke test can't connect from Ubuntu | check `docker compose ps`; if all are healthy, open <https://localhost:8443> in Windows. Docker Desktop's port forwarding into WSL can differ between setups |
| `pull rate limit` | Docker Hub download limit: `docker login` with a free account |
| Browser: "connection is not private" | expected; Caddy's own certificate (see B) |

Everything else: [SERVER_SETUP §9, Troubleshooting](SERVER_SETUP.md#9-troubleshooting).
