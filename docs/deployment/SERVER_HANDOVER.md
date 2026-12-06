# Da Vinci Flow: server request and handover

**For:** the system administrators who will host the application
**From:** the Da Vinci Flow developer
**Status:** application ready to install; waiting for the server details below

---

## 1. What this is

Da Vinci Flow is a small internal web application for course administration: participants and
payments, trainer contracts and fees, and company reporting. About ___ colleagues in different
cities will use it through a web browser. Nobody outside that group needs access.

It will hold **real data, including personal data** (names, Bulgarian personal numbers/ЕГН, IBANs), so
the server is treated as production.

## 2. What is ready on my side

| Item | Status |
|---|---|
| Application code in Git (Django API, Next.js UI, PostgreSQL) | ready |
| Everything runs in Docker containers, started with Docker Compose | ready |
| HTTPS through a Caddy reverse proxy (its own certificate authority, no public certificate needed) | ready |
| Install / update script with automatic backup before every update, health checks and rollback | ready |
| Nightly database backup (verified, checksummed, 14 days kept) as a systemd timer, plus a restore script | ready |
| Step-by-step installation guide: [`docs/deployment/SERVER_SETUP.md`](SERVER_SETUP.md) | ready |
| List of required software: [`docs/deployment/SOFTWARE_REQUIREMENTS.md`](SOFTWARE_REQUIREMENTS.md) | ready |

**How it looks on the server:**

```
Users' browsers ──HTTPS :443──▶ Caddy ──▶ Next.js (web)
                                     └──▶ Django (api) ──▶ PostgreSQL (db)
Developer ──SSH──▶ server ──▶ shell, backups, updates
Django admin at /admin over the VPN (ADMIN-role users only)
```

- Four Docker containers; **only Caddy listens on the network**, on one port (443) and one address that
  you choose. The database and application ports are not reachable from outside the server.
- The containers run as non-root users and restart automatically after a reboot.
- Docker logs are size-limited (at most 50 MB per container).
- All data lives in Docker volumes on the server. Backups go to `/srv/da-vinci-flow/backups`.

## 3. What I need from you

Please fill in the right-hand column (or tell me if something isn't possible).

### Server

| # | Need | Your answer |
|---|---|---|
| 1 | A Linux server or VM: **Ubuntu 22.04/24.04 or Debian 12**, at least **2 CPU, 4 GB RAM, 30 GB disk** (more disk = more backups kept) | |
| 2 | **Docker Engine + Docker Compose plugin** installed from Docker's repository (<https://docs.docker.com/engine/install/>) | |
| 3 | **Outbound internet** from the server to Docker Hub, `registry.npmjs.org` and `pypi.org` (images are built on the server). A Docker Hub account login helps avoid download limits | |
| 4 | The server's time zone / NTP time sync enabled | |

### Access for users

| # | Need | Your answer |
|---|---|---|
| 5 | **The address users will type in the browser**: a host name (e.g. `dvf.<university domain>`) or a fixed IP | |
| 6 | **How users in other cities reach the server**: university network, university VPN, or something else? | |
| 7 | **The server IP address Caddy should listen on** (the one reachable through the answer to 6) | |
| 8 | Firewall: allow **TCP 443** to that address **only from the users' network/VPN**; nothing else needed from them | |

### Access for me (the developer)

| # | Need | Your answer |
|---|---|---|
| 9 | **SSH access** for me (key-based), as a user in the `docker` group. I use it for installs and updates, the admin page (through an SSH tunnel) and fixing data | |
| 10 | A one-time `sudo` (by me or by you) to create `/srv/da-vinci-flow` and install the nightly backup timer (two files in `/etc/systemd/system/`) | |

### Data protection and backups

| # | Need | Your answer |
|---|---|---|
| 11 | **Confirmation that personal data (ЕГН, IBAN, contact details) may be stored on this server**, and who is responsible for it under GDPR (data processor agreement, if required) | |
| 12 | **Somewhere off this server for backup copies** (another server, network storage, …). Copies will be encrypted before they leave the server. Today backups stay on the same disk, so a disk failure would lose them too | |
| 13 | Is the server itself backed up or snapshotted by you? If yes: how often, and how long are copies kept? | |
| 14 | Who to contact if the server is down, and planned maintenance windows | |

## 4. What I will do once I have the answers

1. Create the two settings files on the server. Secrets (database password, application key) are
   generated **on the server** and never sent by email.
2. Run the install script, then create the first administrator account.
3. Turn on the nightly backups and test a restore.
4. Give the users the URL and Caddy's root certificate to install on their devices (so the browser
   trusts the HTTPS connection).

The full procedure is in [`docs/deployment/SERVER_SETUP.md`](SERVER_SETUP.md), §5. You are welcome to
run it yourselves; I'm happy to do it over SSH.

**What I will not do:** expose the database to the network, store secrets in Git, or
copy production data to laptops.

## 5. Ongoing work on the server

| Task | How often | Who | Command |
|---|---|---|---|
| Deploy a new version | when needed | developer | `git pull && scripts/deploy.sh` |
| Database backup | nightly 02:00, and before each deploy | automatic | `scripts/backup_db.sh` |
| Copy backups off the server | nightly, once #12/#13 is decided | your server backup, or an encrypted copy script | (not to personal laptops: personal data) |
| Restore test | every few months | developer | `scripts/restore_db.sh <file>` |
| OS and Docker security updates | your normal schedule | administrators | (tell me before rebooting during working hours) |

## Contact

Developer: slavidimitrov54@gmail.com
