**16**

**DEPLOYMENT & DOCKER**

**v0.1**

Production deployment, Docker Compose, networking, environments, release and rollback specification

**Status: BASELINE FOR IMPLEMENTATION**

Depends on specifications 01–15

# 1. Purpose and deployment principles

This specification defines how the application is packaged, deployed, updated, isolated and operated on the owner-controlled Linux server. It converts the architectural decisions from documents 01–15 into an executable deployment contract for development, staging and production.

- Private-by-default: the administrative application is reachable only through WireGuard VPN.

- One-server start: production initially runs on one Linux host, while components remain isolated in containers.

- Immutable application images: releases are built once and deployed by image digest/tag, not by editing files on the server.

- Data outside containers: PostgreSQL data, generated documents, configuration and backups survive container replacement.

- No public database/API ports: PostgreSQL, Django (api) and Next.js are reachable only through private Docker networks.

- Reproducible environments: LOCAL, STAGING and PRODUCTION use the same container topology with environment-specific configuration.

- Safe change management: migrations, health checks, smoke tests and rollback are mandatory parts of release.

| **Locked technology choice —** Docker Engine + Docker Compose on Ubuntu Server LTS. Kubernetes, Swarm, Redis and external message brokers are out of scope for v0.1. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------|

<img src="assets/16/media/image1.png" style="width:6.9in;height:4.04143in" />

# 2. Environment model

| **Environment** | **Purpose**                                   | **Data**                     | **Access** | **Deployment policy**                       |
|-----------------|-----------------------------------------------|------------------------------|------------|---------------------------------------------|
| LOCAL           | Developer workstation / AI coding environment | Synthetic only               | localhost  | docker compose, developer-controlled        |
| STAGING         | Integration, migration and release validation | Synthetic or anonymized      | VPN only   | automatic or one-command deployment         |
| PRODUCTION      | Real business operations                      | Real personal/financial data | VPN only   | controlled deployment from main/release tag |

| **Rule —** Production data must never be copied to LOCAL. If realistic staging data are needed, use generated or explicitly anonymized fixtures. |
|--------------------------------------------------------------------------------------------------------------------------------------------------|

# 3. Host operating system and base hardening

- Ubuntu Server LTS, minimal installation, x86_64/amd64 unless the actual server platform requires arm64.

- Dedicated non-root deployment account, e.g. courseadmin; interactive root login disabled.

- SSH key authentication only; password SSH login disabled after bootstrap.

- SSH permitted by firewall only from the WireGuard subnet.

- Automatic security updates enabled for OS security patches; application upgrades remain controlled releases.

- Host time synchronized using systemd-timesyncd/chrony; server timezone may remain UTC while application business timezone is configured explicitly.

- Docker daemon socket is accessible only to trusted administrators; membership in docker group is treated as root-equivalent access.

# 4. VPN, firewall and network exposure

WireGuard remains a host-level service, not an application container. This keeps recovery and administrative access independent from Docker runtime health.

<img src="assets/16/media/image2.png" style="width:6.9in;height:3.05571in" />

| **Traffic** | **Source**          | **Destination**      | **Policy**           |
|-------------|---------------------|----------------------|----------------------|
| WireGuard   | Internet            | UDP 51820 on host    | ALLOW                |
| HTTPS       | 10.20.0.0/24        | VPN-bound Caddy :443 | ALLOW                |
| SSH         | 10.20.0.0/24        | Host :22             | ALLOW                |
| PostgreSQL  | Any external source | 5432                 | DENY / not published |
| Django API  | Any external source | 8000                 | DENY / not published |
| Next.js     | Any external source | 3000                 | DENY / not published |

| **Binding rule —** Caddy should bind the host HTTPS port to the WireGuard address (for example 10.20.0.1:443) or be protected by equivalent host firewall rules. Do not publish 443 on every host interface by accident. |
|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 5. Container topology

| **Service** | **Image / runtime**                   | **Responsibility**                                         | **Published port?**       | **Persistent data?** |
|-------------|---------------------------------------|------------------------------------------------------------|---------------------------|----------------------|
| caddy       | Pinned Caddy image                    | TLS termination, reverse proxy, security headers           | 443 to VPN interface only | Caddy data/config    |
| web         | Custom Next.js image                  | Administrative user interface                              | No                        | No                   |
| api         | Custom Python/Django image (gunicorn)           | API and domain application services                        | No                        | No                   |
| worker      | Same backend image, worker command    | Background jobs                                            | No                        | No                   |
| scheduler   | Same backend image, scheduler command | Creates due scheduled jobs; singleton via DB advisory lock | No                        | No                   |
| db          | Pinned PostgreSQL major image         | Primary relational database                                | No                        | PostgreSQL volume    |

| **Image reuse —** api, worker and scheduler should use the same backend image and Git commit. Their difference is the startup command only. This prevents business-code drift between runtime processes. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 6. Docker networks

Use explicit Docker networks; do not rely on the implicit default network.

| **Network** | **Members**                | **Purpose**                                                          |
|-------------|----------------------------|----------------------------------------------------------------------|
| edge_net    | caddy, web, api            | Reverse proxy path. Caddy can reach web/API; no database lives here. |
| app_net     | api, worker, scheduler, db | Backend-to-database and internal application traffic.                |

- web joins edge_net only.

- db joins app_net only.

- api joins both edge_net and app_net because it serves HTTP internally and accesses PostgreSQL.

- worker and scheduler join app_net only.

- Set internal: true for app_net if compatible with required outbound behavior; otherwise control egress explicitly at host/network level.

# 7. Persistent storage and volumes

| **Data**             | **Recommended host path / volume**              | **Backup class**                | **Notes**                                                                |
|----------------------|-------------------------------------------------|---------------------------------|--------------------------------------------------------------------------|
| PostgreSQL data      | named volume or /srv/course-admin/data/postgres | Critical                        | Never bind to a temporary container filesystem.                          |
| Documents            | /srv/course-admin/data/documents                | Critical                        | Generated/final files; immutable finalized documents.                    |
| Caddy data           | /srv/course-admin/data/caddy                    | Important                       | Internal CA/private key if Caddy internal PKI is used. Protect strongly. |
| App config           | /srv/course-admin/config                        | Important                       | Non-secret configuration only.                                           |
| Secrets              | /srv/course-admin/secrets                       | Critical                        | 0600/0700, not committed to Git.                                         |
| Local backup staging | /srv/course-admin/backups                       | Critical but insufficient alone | Must be replicated off-site.                                             |

| **Do not treat container volumes as backup —** A Docker volume is persistent storage, not a backup. Backup and disaster recovery are specified separately in document 17. |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 8. Docker image construction

All custom images must be reproducible, minimal and built through multi-stage Dockerfiles.

| **Image** | **Build requirements**                                                                                                                                       |
|-----------|--------------------------------------------------------------------------------------------------------------------------------------------------------------|
| web       | Multi-stage Node build; install dependencies from lockfile; build Next.js; runtime stage contains only production artifacts; run as non-root user.           |
| backend   | Pinned Python base; install from locked dependency set; compile/install application; runtime stage excludes compilers where practical; run as non-root user. |
| db/caddy  | Use official images pinned to approved major/minor or digest according to release policy; never use floating latest in production.                           |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th># Required image metadata (example)<br />
org.opencontainers.image.revision=$GIT_SHA<br />
org.opencontainers.image.version=$RELEASE_VERSION<br />
org.opencontainers.image.created=$BUILD_TIMESTAMP</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

- Use .dockerignore to exclude .git, local secrets, test caches, node_modules, virtualenvs and generated artifacts.

- Do not bake .env, private keys, database dumps, documents or production configuration into images.

- Dependency lockfiles are mandatory and CI verifies deterministic installs.

- Security scanning is performed on built images before production promotion.

# 9. Docker Compose file strategy

Keep one canonical topology and layer environment-specific settings rather than maintaining unrelated compose files.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>compose.yaml # canonical services, networks, health checks<br />
compose.local.yaml # local ports, hot reload, developer mounts<br />
compose.staging.yaml # staging resource/config overrides<br />
compose.production.yaml # production restart/resource/security overrides<br />
.env.example # documented non-secret variable names only</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Production command —** The deployed configuration must be inspectable with \`docker compose -f compose.yaml -f compose.production.yaml config\` before apply. CI should validate this rendered configuration. |
|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 10. Canonical Compose contract

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>services:<br />
caddy:<br />
image: caddy:&lt;PINNED_VERSION&gt;<br />
restart: unless-stopped<br />
networks: [edge_net]<br />
ports:<br />
- "10.20.0.1:443:443"<br />
volumes:<br />
- ./config/Caddyfile:/etc/caddy/Caddyfile:ro<br />
- caddy_data:/data<br />
<br />
web:<br />
image: registry.example/course-admin-web:${APP_IMAGE_TAG}<br />
restart: unless-stopped<br />
networks: [edge_net]<br />
<br />
api:<br />
image: registry.example/course-admin-api:${APP_IMAGE_TAG}<br />
restart: unless-stopped<br />
networks: [edge_net, app_net]<br />
depends_on:<br />
db:<br />
condition: service_healthy<br />
<br />
worker:<br />
image: registry.example/course-admin-api:${APP_IMAGE_TAG}<br />
command: ["python", "-m", "app.worker"]<br />
restart: unless-stopped<br />
networks: [app_net]<br />
<br />
scheduler:<br />
image: registry.example/course-admin-api:${APP_IMAGE_TAG}<br />
command: ["python", "-m", "app.scheduler"]<br />
restart: unless-stopped<br />
networks: [app_net]<br />
<br />
db:<br />
image: postgres:&lt;PINNED_MAJOR&gt;<br />
restart: unless-stopped<br />
networks: [app_net]<br />
volumes:<br />
- postgres_data:/var/lib/postgresql/data<br />
<br />
networks:<br />
edge_net: {}<br />
app_net: {}<br />
<br />
volumes:<br />
postgres_data: {}<br />
caddy_data: {}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Specification, not copy-paste production file —** Exact image tags, secrets, health commands, resource limits and volume paths are filled during implementation. The production file must satisfy every rule in this document. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 11. Configuration and secrets

| **Category**          | **Examples**                                       | **Storage**                                              |
|-----------------------|----------------------------------------------------|----------------------------------------------------------|
| Non-secret            | APP_ENV, APP_TIMEZONE, LOG_LEVEL, MAX_UPLOAD_MB    | Environment / compose env file                           |
| Secret                | DATABASE_PASSWORD, SESSION_SECRET, encryption keys | Docker secret/file mounted from protected host directory |
| Infrastructure secret | WireGuard private keys, Caddy CA key               | Host/service-owned protected files                       |

- No production secret is committed to Git or stored in \`.env.example\`.

- Secret files on the host use least-readable permissions and are owned by the deployment/security account.

- The application reads secrets from mounted files or environment variables populated at runtime; logs must never print secret values.

- Key rotation procedure must support overlapping old/new application encryption keys where data decryption requires it.

# 12. Reverse proxy and internal HTTPS

Caddy is the only HTTP entry point. It terminates HTTPS and routes browser traffic to web/API without exposing their container ports on the host.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>https://admin.internal {<br />
tls internal<br />
<br />
handle /api/* {<br />
reverse_proxy api:8000<br />
}<br />
<br />
handle {<br />
reverse_proxy web:3000<br />
}<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

- The internal CA root certificate is installed only on authorized administrative devices.

- Caddy security headers must align with 09 Security & Privacy and frontend requirements.

- Large request body limits are configured consistently in Caddy and Django/gunicorn for bank/document uploads.

- WebSocket/SSE support is enabled only if later UI job-status implementation actually requires it; polling is acceptable for v0.1.

# 13. Health checks and readiness

| **Component** | **Liveness**                | **Readiness**                                                         |
|---------------|-----------------------------|-----------------------------------------------------------------------|
| web           | Process responds            | HTTP \`/health\` or equivalent rendered route responds                |
| api           | Process responds            | \`/health/ready\` verifies DB connectivity and required configuration |
| db            | pg_isready                  | Accepts authenticated connection                                      |
| worker        | Heartbeat/DB lease activity | Can claim and execute a no-op/health job or reports heartbeat         |
| scheduler     | Process heartbeat           | Holds/attempts scheduler lock and can access DB                       |
| caddy         | Container running           | HTTPS request to application health endpoint succeeds                 |

| **Readiness is not liveness —** Do not restart a healthy process merely because a downstream dependency has a temporary outage unless recovery policy explicitly requires it. |
|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 14. Database migrations during deployment

Django migrations follow document 07. Application release and schema migration are one controlled deployment transaction at the operational level, even though they may be separate commands.

1.  Put production in deployment/maintenance mode if the migration is not fully backward compatible.

2.  Create and verify pre-deployment database backup according to the release risk level.

3.  Pull/build the exact release images.

4.  Run \`python manage.py migrate\` using the new backend image as a one-off Compose command.

5.  Start/update application services.

6.  Run health checks and production smoke tests.

7.  Remove maintenance mode only after success.

| **Migration failure —** If a migration fails, stop deployment and follow migration recovery rules from 07. Never repeatedly restart services against an unknown partially migrated schema. |
|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 15. CI/CD pipeline

<img src="assets/16/media/image3.png" style="width:6.9in;height:2.56286in" />

| **Stage**           | **Mandatory checks / output**                                                  |
|---------------------|--------------------------------------------------------------------------------|
| Validate            | Formatting, linting, type checks, compose config validation                    |
| Test                | Unit, integration, migration, API contract, E2E/security gates per document 15 |
| Build               | web + backend images tagged with Git SHA and release version                   |
| Scan                | Dependency and container image vulnerability scan                              |
| Publish             | Push immutable images to registry; record digests                              |
| Staging             | Deploy exact image digests, run migrations and smoke tests                     |
| Production approval | Explicit approval for production promotion                                     |
| Production          | Deploy exact staging-tested image digests; post-deploy verification            |

# 16. Release identity and image pinning

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>Release version: v0.1.0<br />
Git commit: &lt;40-char SHA&gt;<br />
Web image: registry/.../web@sha256:&lt;digest&gt;<br />
Backend image: registry/.../api@sha256:&lt;digest&gt;<br />
DB migration: applied Django migrations (leaf per app)<br />
Compose revision: &lt;Git SHA&gt;</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

- Production deployment record stores all identifiers above.

- Do not redeploy a mutable tag whose digest changed.

- Staging and production promotion should use the same already-built image digests whenever possible.

# 17. Production deployment runbook

| **Step** | **Command/action**                 | **Success condition**                                                 |
|----------|------------------------------------|-----------------------------------------------------------------------|
| 1        | Connect through VPN and SSH        | Host reachable; correct server identity                               |
| 2        | Verify disk/RAM/backup state       | Enough capacity; recent backup healthy                                |
| 3        | Fetch deployment repository/config | Expected Git release/tag checked out                                  |
| 4        | Render Compose config              | No missing variables; no unintended published ports                   |
| 5        | Pull immutable images              | Expected image digests present                                        |
| 6        | Run preflight checks               | DB reachable; secrets readable; document storage writable             |
| 7        | Backup if required                 | Verified backup artifact created/off-site queued                      |
| 8        | Run migrations                     | Django migrations at expected leaf nodes (`showmigrations`)                                              |
| 9        | \`docker compose up -d\`           | All required services started                                         |
| 10       | Wait for health/readiness          | All critical health checks green                                      |
| 11       | Run smoke tests                    | Login, course read, trainer read, job queue, document storage succeed |
| 12       | Record release                     | Version/digests/operator/timestamp/audit record saved                 |

# 18. Rollback strategy

Rollback is classified by whether the release changed database schema/data in a reversible, backward-compatible way.

| **Scenario**                                   | **Rollback action**                                                                               |
|------------------------------------------------|---------------------------------------------------------------------------------------------------|
| App-only release or backward-compatible schema | Redeploy previous web/backend image digests; keep DB.                                             |
| Expand migration already applied               | Usually deploy previous app only if previous app is compatible with expanded schema.              |
| Breaking/contract migration                    | Use documented migration recovery/restore plan; application image rollback alone is unsafe.       |
| Corrupt generated artifacts                    | Restore/recreate documents from source snapshot only if permitted by document immutability rules. |
| PostgreSQL major upgrade failure               | Restore/rollback according to explicit DB upgrade runbook; never improvise in production.         |

| **No blind down migrations —** Production rollback must not automatically execute \`migrate APP PREVIOUS\` unless that exact downgrade is tested and approved. Restore from a verified backup may be safer. |
|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 19. Restart, shutdown and maintenance behavior

- Use \`restart: unless-stopped\` (or equivalent approved policy) for long-running production services.

- API/web should handle SIGTERM and stop accepting new work before process exit.

- Worker finishes or safely abandons leased jobs according to document 14; leases allow recovery by another worker.

- Scheduler singleton ownership is released by DB connection termination and re-acquired by a healthy scheduler instance.

- Planned maintenance must avoid killing PostgreSQL during active migration or backup steps.

- Host reboot test is part of staging acceptance: all services must restore automatically and become healthy without manual DB repair.

# 20. Resource limits and capacity guardrails

Initial sizing is intentionally conservative; actual limits are tuned after observability data are available.

| **Component** | **Initial guidance**       | **Guardrail**                                                                                      |
|---------------|----------------------------|----------------------------------------------------------------------------------------------------|
| PostgreSQL    | Largest memory share       | Do not allow OOM competition with build processes; production images are built in CI, not on host. |
| API           | 1–2 workers initially      | Increase only after DB connection pool sizing and load tests.                                      |
| Worker        | Low bounded concurrency    | Document rendering/import jobs must have explicit concurrency caps.                                |
| Scheduler     | 1 active logical scheduler | Multiple containers are unnecessary in v0.1; DB lock remains safety mechanism.                     |
| Web/Caddy     | Small footprint            | CPU/memory limits should not cause false outages during normal admin usage.                        |

- Production host must keep free disk headroom; alerts should trigger well before filesystem exhaustion.

- Docker JSON log growth must be bounded via log rotation or external logging configuration.

# 21. Runtime logs and observability integration

| **Source**       | **Logging behavior**                                                                                |
|------------------|-----------------------------------------------------------------------------------------------------|
| caddy            | Access/error logs without leaking sensitive query/body data; request IDs preserved where practical. |
| web              | Structured application errors; no client PII in arbitrary debug logs.                               |
| api              | Structured JSON logs; correlation/request ID; audit separate from operational logs.                 |
| worker/scheduler | job_id, job_type, attempt, duration, result code; no secret payload dumps.                          |
| db               | Operational PostgreSQL logs; sensitive SQL/value logging disabled in production.                    |

| **Document 18 —** Metrics, alert thresholds and operational dashboards are finalized in 18 — Observability & Operations. Deployment must expose the health/metrics hooks that document requires. |
|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 22. Dependency and platform upgrade policy

| **Change**              | **Policy**                                                                                |
|-------------------------|-------------------------------------------------------------------------------------------|
| Application release     | Normal CI/CD + staging promotion                                                          |
| Docker Engine/Compose   | Planned host maintenance; verify compatibility in staging/clone first                     |
| PostgreSQL minor update | Regular maintenance after backup; health/smoke tests                                      |
| PostgreSQL major update | Separate migration project with dump/restore or supported upgrade path; explicit rollback |
| Caddy major/minor       | Review config compatibility and internal CA behavior before production                    |
| Base OS LTS upgrade     | Separate infrastructure change with tested recovery path                                  |

# 23. Local development contract

- \`docker compose -f compose.yaml -f compose.local.yaml up\` starts a usable developer stack.

- Local web/API may publish localhost ports for debugging; this exception must not leak into production compose files.

- Local PostgreSQL uses synthetic fixtures and disposable volumes.

- Hot reload/bind mounts are local-only.

- The same Django migration set is used in all environments.

- A developer can reset local state with an explicit destructive helper script that refuses to run when APP_ENV=production.

# 24. Staging contract

- Staging mirrors production service topology: Caddy, web, API, worker, scheduler and PostgreSQL.

- Staging is VPN-only and must not share the production database, secrets or document volume.

- Release candidates run migrations and smoke tests in staging before production approval.

- Failure-injection and restore exercises may run in staging.

- Staging can use lower resource limits but must preserve the same security boundaries and route structure.

# 25. Production host directory layout

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>/srv/course-admin/<br />
├── deploy/ # checked-out deployment repo / compose files<br />
├── config/<br />
│ ├── Caddyfile<br />
│ └── app.env # non-secret values only<br />
├── secrets/ # chmod 0700 directory<br />
│ ├── db_password<br />
│ ├── session_secret<br />
│ └── app_encryption_key<br />
├── data/<br />
│ ├── documents/<br />
│ └── caddy/<br />
├── backups/ # local staging before off-site copy<br />
└── runbooks/ # operational instructions / recovery docs</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **PostgreSQL location —** The PostgreSQL data directory may be a Docker named volume rather than a visible host subdirectory. Whatever method is chosen must be explicitly documented and covered by backup/restore procedures. |
|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|

# 26. Deployment acceptance criteria

- Fresh server bootstrap can install the approved Docker runtime and start the stack from documented configuration.

- Only WireGuard UDP is reachable publicly; application HTTPS and SSH require VPN.

- PostgreSQL, Django (api) and Next.js container ports are not exposed to the public host interface.

- Production starts after host reboot without manual intervention.

- All critical services have meaningful health/readiness checks.

- Database migrations can be executed as a one-off release step and are recorded.

- A failed new app image can be rolled back to the previous digest when DB compatibility permits.

- Secrets are absent from Git, container images, \`docker inspect\` output where avoidable, and normal logs.

- Document and DB persistent storage survive container recreation.

- Staging and production are isolated by data, volumes, secrets and configuration.

- CI produces immutable image identifiers and blocks failed quality/security gates.

- Production smoke tests validate authentication, representative API read, background job path and document storage.

- Deployment event records release version, Git SHA, image digests, migration head, operator and timestamp.

# 27. Implementation order

8.  Create repository \`infra/\` and canonical Compose topology.

9.  Create production-quality multi-stage Dockerfiles for web and backend.

10. Add local Compose override and prove full stack on developer machine.

11. Implement \`/health/live\` and \`/health/ready\` endpoints plus DB healthcheck.

12. Add worker and scheduler commands using the shared backend image.

13. Define persistent document/Caddy/PostgreSQL storage and ownership.

14. Configure host-level WireGuard and firewall on staging server.

15. Configure Caddy internal HTTPS and install CA root on authorized test device.

16. Add staging Compose override and deploy first vertical slice.

17. Build CI pipeline: validate → tests → build → scan → publish.

18. Add migration release command and preflight/smoke scripts.

19. Implement immutable release record and rollback script/runbook.

20. Bootstrap production host only after staging acceptance passes.

21. Connect deployment to documents 17 (Backup/DR) and 18 (Observability/Operations).

# 28. Required implementation artifacts

| **Artifact**                | **Required purpose**                              |
|-----------------------------|---------------------------------------------------|
| Dockerfile.web              | Production Next.js image                          |
| Dockerfile.api              | Shared Django API/worker/scheduler image             |
| compose.yaml                | Canonical topology                                |
| compose.local.yaml          | Developer overrides                               |
| compose.staging.yaml        | Staging overrides                                 |
| compose.production.yaml     | Production overrides                              |
| Caddyfile                   | VPN-bound HTTPS and reverse proxy                 |
| .env.example                | Documented non-secret configuration keys          |
| scripts/preflight.sh        | Configuration, disk, secrets, connectivity checks |
| scripts/migrate.sh          | One-off Django migration command (`manage.py migrate`)                 |
| scripts/smoke.sh            | Post-deploy smoke tests                           |
| scripts/deploy.sh           | Controlled Compose release execution              |
| scripts/rollback.sh         | Previous image digest rollback when schema-safe   |
| docs/runbooks/deployment.md | Human deployment procedure                        |
| docs/runbooks/rollback.md   | Human rollback/recovery decision tree             |

# 29. Definition of Done for Deployment & Docker

Deployment implementation is complete only when all of the following are true:

- A clean developer machine can start the application from documented commands.

- A clean staging host can be provisioned and deployed without undocumented manual edits.

- Production Compose publishes no unintended application/database ports.

- All images run as non-root where technically feasible and pass approved image scans.

- All persistent paths have ownership, backup classification and restore owner documented.

- Staging migration + smoke + rollback exercise has succeeded.

- Production deployment procedure is executable by a second administrator using only the runbook.

- Security controls from 09 and quality gates from 15 pass.

- No secret or production data exists in repository history or built images.

- Release identity is reproducible from Git SHA, image digest and Django migration state.

# 30. Handoff to the next specifications

This document establishes the runtime and release platform. It intentionally does not define backup retention/restore objectives or operational monitoring thresholds in full detail. Those are finalized next:

- 17 — Backup, Restore & Disaster Recovery: RPO/RTO, PostgreSQL/document backup, off-site copies, encryption, restore drills and disaster runbooks.

- 18 — Observability & Operations: metrics, logs, alerts, dashboards, health monitoring, capacity and routine operational procedures.

- 19 — Implementation Plan: milestones, vertical slices, coding order, dependencies and release plan for the entire application.

**END OF SPECIFICATION 16 — DEPLOYMENT & DOCKER v0.1**
