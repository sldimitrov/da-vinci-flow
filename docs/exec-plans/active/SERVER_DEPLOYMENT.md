# Execution plan: first server deployment

**Goal:** run the whole application on the university server so colleagues in other cities can use it
through a browser, while the developer can still inspect and fix data (admin, shell, backups).
**Started:** 2026-11-25
**Guide for operators:** [docs/deployment/SERVER_SETUP.md](../../deployment/SERVER_SETUP.md)
**Specs:** 09 Security & Privacy, 16 Deployment & Docker, 17 Backup & Restore, 18 Observability.

## Decisions

| Date | Decision | Where |
|---|---|---|
| 2026-11-25 | The server holds real data, so it is production: `DJANGO_DEBUG=False`, backups required | this plan |
| 2026-11-25 | Django admin may be switched on there (`DJANGO_ADMIN_ENABLED`), reachable only through an SSH tunnel, ADMIN role only; amended 2026-12-06: routed through Caddy, so reachable over the VPN | [ADR-0005](../../adr/0005-production-admin-access.md) (proposed) |
| 2026-11-25 | Work in small iterations, each reviewed before the next | this plan |

## Iterations

| # | Scope | State |
|---|---|---|
| 1 | Django ready for production: gunicorn, WhiteNoise, proxy HTTPS header, security headers, secret-key guard, strict true/false env parsing, `DJANGO_ADMIN_ENABLED`, admin limited to the ADMIN role | done (not yet committed) |
| 2 | Backend Docker image (`backend/Dockerfile`, non-root, gunicorn, collectstatic at build, liveness health check); CI builds it | done (not yet committed) |
| 3 | Frontend Docker image (Next.js standalone output, non-root, liveness health check; `APP_ENV`/`BACKEND_URL` build arguments); CI builds it | done (not yet committed) |
| 4 | Compose topology (caddy / web / api / db, `edge_net` + `app_net`, volumes, health checks), `compose.local.yaml` / `compose.production.yaml` overlays, root `.env.example`, Caddyfile (`tls internal`, `/admin` and `/static` not routed); admin port on `127.0.0.1` only | done (not yet committed) |
| 5 | `scripts/`: preflight, deploy (build per commit → backup → migrate with new image → switch → smoke test → deploy log), rollback (image switch only), backup (verified `pg_dump`, checksum, retention, systemd timer), restore (into a new database, then swap; old one kept) | done (not yet committed) |
| 6 | Complete `SERVER_SETUP.md` and README; CI: start the stack and run the smoke test; first real install on the server | next |

## Open questions

- **How testers reach the server** (SSH tunnel, university VPN or WireGuard): unknown; the stack will
  bind Caddy to a configurable address so any of them works.
- **Hosting real personal data (ЕГН, IBAN) on a university server:** needs confirmation that this is
  allowed (GDPR processor question).
- **Known deviations from spec 16 (accepted for the first server):** images are built on the server
  (no registry yet; spec 16 §20 wants CI-built images); secrets live in a `chmod 600` env file, not
  Docker secret files (spec 16 §11), because Django reads environment variables only; backups are a nightly verified `pg_dump` on the same server (RPO up to 24 h), not pgBackRest with WAL archiving and an encrypted off-site copy (spec 17 §5); no maintenance page during deploys (a few seconds offline).
- **Off-site backups:** where can an encrypted copy go (university storage, a second machine)? Needed
  before the data matters (spec 17 §3.2).
- **Not covered yet:** worker/scheduler containers (no jobs exist), VPN/firewall setup, backup alerts
  (spec 17 §13).
