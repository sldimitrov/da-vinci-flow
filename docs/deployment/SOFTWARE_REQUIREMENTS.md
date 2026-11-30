# Da Vinci Flow: software requirements

What has to be installed to run Da Vinci Flow on a server or a new machine.

**In short:** the server needs only Linux, Docker and Git. The application brings everything else with
it: Python, Node.js, PostgreSQL and Caddy run inside Docker containers and are downloaded
automatically, at fixed versions. Nothing is installed on users' computers apart from a web browser.

---

## 1. Server (test or production)

### 1.1 Hardware

| Resource | Minimum | Notes |
|---|---|---|
| CPU | 2 cores, 64-bit (x86-64) | |
| Memory | 4 GB RAM | |
| Disk | 30 GB | more disk = more database backups kept |
| Network | fixed IP address or host name | reachable by the users (university network or VPN) |

### 1.2 Software installed on the server

| Software | Version | Purpose |
|---|---|---|
| Linux | Ubuntu Server 22.04 / 24.04 LTS or Debian 12, 64-bit | operating system |
| Docker Engine | current stable release (tested with 29.x) | runs the application containers |
| Docker Compose plugin (`docker compose`) | current stable release (tested with 5.x) | starts the containers together |
| Docker Buildx plugin | installed with Docker Engine | builds the application images |
| Git | any recent version | downloads the code and updates |
| OpenSSH server | any | remote administration by the developer |
| systemd | part of the operating system | starts Docker after a reboot; runs the nightly backup |
| `bash`, `curl`, `sed`, `grep`, `coreutils`, `findutils`, `util-linux` | part of the operating system (`curl` may need `apt install curl` on minimal images) | used by the deploy, backup and restore scripts |
| `python3` *(optional)* | part of Ubuntu | only to generate passwords and keys (`openssl rand` works too) |

Docker Engine, the Compose plugin and Buildx are installed together from Docker's official package
repository: <https://docs.docker.com/engine/install/>. The packages in the operating system's own
repository may be too old.

### 1.3 Software inside the containers (not installed by hand)

Downloaded and built automatically by the installation script. Versions are fixed in the repository,
so every installation is identical.

| Container | Software and version | Purpose |
|---|---|---|
| `caddy` | Caddy 2.11.8 | HTTPS and reverse proxy; the only network entry point |
| `web` | Node.js 22.23.5, Next.js 16 | user interface |
| `api` | Python 3.12.16, Django 6.1, Django REST Framework, gunicorn | application and business logic (API) |
| `db` | PostgreSQL 17.11 | database |

The exact library versions are listed in `backend/requirements.txt` (Python) and
`frontend/package-lock.json` (JavaScript).

### 1.4 Network access

**Incoming:** only HTTPS on TCP port **443**, and only from the users' network or VPN. SSH (port 22)
from the administrators and the developer. No other ports.

**Outgoing** (needed when installing and when updating, because the images are built on the server):

| Destination | For |
|---|---|
| `registry-1.docker.io`, `auth.docker.io`, `production.cloudflare.docker.com` (Docker Hub) | base images (Caddy, PostgreSQL, Python, Node.js) |
| `pypi.org`, `files.pythonhosted.org` | Python packages |
| `registry.npmjs.org` | JavaScript packages |
| the Git repository host (e.g. `github.com`) | application code |

A free Docker Hub account (`docker login`) avoids Docker Hub's download limits.

---

## 2. Developer machine

Only needed to change the code, not to run the application.

| Software | Version | Purpose |
|---|---|---|
| Git | any recent version | source code |
| Python | 3.12 or newer | Django backend (development server, tests) |
| Node.js with npm | 20.9 or newer (the production image uses 22) | Next.js frontend (development server, build) |
| Docker Desktop (Windows/macOS) or Docker Engine (Linux) | current stable release | local database; full application in containers |
| WSL 2 with Ubuntu *(Windows only, optional)* | | rehearsing the Linux server scripts |
| Code editor | e.g. Visual Studio Code | |

---

## 3. Users

| Software | Version |
|---|---|
| Web browser | current Google Chrome, Microsoft Edge or Mozilla Firefox |

Each device needs the application's root certificate installed once (a file provided by the
administrator), so that the browser trusts the HTTPS connection. No other software is installed on
users' computers.

---

*Details of the installation: [SERVER_SETUP.md](SERVER_SETUP.md). What is needed from the server
administrators: [SERVER_HANDOVER.md](SERVER_HANDOVER.md).*
