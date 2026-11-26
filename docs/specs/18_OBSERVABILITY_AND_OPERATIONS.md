**18 — OBSERVABILITY &  
OPERATIONS**

**v0.1**

Operational specification for monitoring, logging, alerting, dashboards, incident response, maintenance and day-to-day production operations.

**Operational control model**

<table>
<colgroup>
<col style="width: 33%" />
<col style="width: 33%" />
<col style="width: 33%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>OBSERVE<br />
Metrics + structured logs + correlation IDs</strong></th>
<th><strong>ACT<br />
Alerts + runbooks + explicit ownership</strong></th>
<th><strong>IMPROVE<br />
Incident review + capacity + maintenance</strong></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

**Status: DESIGN BASELINE • System: Course Administration Platform**

# 1. Purpose and scope

This document defines how the production platform is observed, operated and supported after deployment. It turns the architecture, security, background jobs, backups and business workflows into an explicit operational model with measurable health signals, actionable alerts and repeatable runbooks.

- Operational monitoring must detect service degradation before it becomes silent data corruption or prolonged user impact.

- Observability data must be useful for diagnosis without leaking EGN/LNCH, full IBANs, document contents, passwords, secrets or access tokens.

- The monitoring stack is an operational dependency, not a source of business truth. PostgreSQL and immutable business/audit records remain authoritative.

- Every critical alert has an owner, a severity, a runbook and a clear recovery/verification step.

- Operations are performed only through approved VPN/SSH/application access paths defined by the security and deployment specifications.

## 1.1 Out of scope

- A public status page for course participants or trainers.

- A full SIEM/SOC platform for enterprise-scale threat hunting.

- 24×7 high-availability multi-region operations in v0.1.

- Business analytics that belong to Process C rather than technical operations.

- Replacing AuditEvent with log files; audit remains a separate durable domain control.

# 2. Operational objectives and service levels

The platform is an internal administrative system. v0.1 therefore optimizes for reliable business-hours operation, strong recoverability and fast diagnosis rather than expensive always-on high-availability infrastructure.

| **Objective**             | **v0.1 target**                                             | **Measurement**                                           |
|---------------------------|-------------------------------------------------------------|-----------------------------------------------------------|
| Production availability   | ≥ 99.5% monthly excluding approved maintenance              | Synthetic/internal health checks through VPN network path |
| Standard API latency      | p95 \< 500 ms for normal CRUD/read-model requests           | HTTP server histogram by route template                   |
| Heavy report/list latency | p95 \< 2 s for approved report/list endpoints               | HTTP histogram + query timing                             |
| Unexpected server errors  | \< 1% of requests over 15 min; 5xx spikes alert immediately | HTTP status counter                                       |
| Critical job delay        | Oldest READY critical job \< 5 min under normal load        | background job queue metrics                              |
| Scheduler freshness       | Heartbeat / last successful tick \< 2 min                   | scheduler metric                                          |
| Backup freshness          | Within policy from document 17                              | backup monitor/exported status                            |
| Detection target          | Critical technical failures detected in ≤ 5 min             | alert timestamps                                          |

These are engineering baselines. They may be tightened after real usage data exists; changes require a documented capacity/operations decision, not hidden dashboard edits.

# 3. Observability architecture

<img src="assets/18/media/image4.png" style="width:6.8in;height:3.825in" />

The default self-hosted observability stack is intentionally small: Prometheus for metrics, Loki for operational logs, Grafana for dashboards/alert visualization, and Grafana Alloy (or an equivalent approved collector) for collection/forwarding. The stack runs as separate containers and is reachable only through the VPN/admin network.

## 3.1 Optional tracing

Full distributed tracing is not mandatory in v0.1 because the platform is a modular monolith with a small number of services. All code must nevertheless propagate correlation identifiers, and instrumentation should remain OpenTelemetry-compatible so Tempo or another trace backend can be introduced later without redesigning business APIs.

## 3.2 Separation from application runtime

- A failure in Grafana/Loki/Prometheus must not block business transactions.

- Application containers write structured logs to stdout/stderr; they do not call Grafana/Loki directly inside business transactions.

- Metrics collection is pull-based where practical; health checks are lightweight and never execute business mutations.

- Observability storage has independent retention and is not included in transactional business backups unless explicitly configured.

# 4. Signal model

<img src="assets/18/media/image5.png" style="width:6.8in;height:3.57in" />

| **Signal**       | **Mandatory content**                                                                                                 | **Must not contain**                                                             |
|------------------|-----------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------|
| Metrics          | Counts, rates, histograms, queue depth, resource saturation, timestamps                                               | Names, EGN/LNCH, IBAN, raw document text, free-form user input                   |
| Operational logs | timestamp, level, service, environment, event, request_id/job_id, route template, status, duration, safe entity UUIDs | Secrets, tokens, passwords, full identifiers, request/response bodies by default |
| Correlation      | request_id, trace/correlation ID, job_id, deployment/release ID                                                       | Sensitive business values                                                        |
| AuditEvent       | Who changed what domain action and when; immutable domain evidence                                                    | Operational debug payloads or full secret values                                 |

# 5. Structured logging contract

All production services emit machine-readable JSON logs. Human-friendly local development output may differ, but semantic fields must remain equivalent.

> {  
> "timestamp": "2026-09-23T18:42:11.123Z",  
> "level": "INFO",  
> "service": "api",  
> "environment": "production",  
> "event": "http.request.completed",  
> "request_id": "req_01...",  
> "company_id": "uuid",  
> "user_id": "uuid",  
> "method": "POST",  
> "route": "/api/v1/trainer-assignments/{id}/accept",  
> "status_code": 200,  
> "duration_ms": 84,  
> "release": "sha256:..."  
> }

## 5.1 Logging rules

- Never log plaintext passwords, session cookies, bearer tokens, encryption keys or secrets.

- Do not log raw request/response bodies for endpoints containing personal or financial data.

- Use route templates rather than raw URLs where path segments can contain identifiers.

- Entity UUIDs may be logged when operationally useful; personal identifiers and bank account data are masked/omitted.

- Exception logs include exception class, safe message, request_id/job_id and stack trace only in protected operational storage.

- A single business request keeps the same request_id through web → API → job/outbox scheduling where possible.

## 5.2 Log levels

| **Level** | **Use**                                                                                                              |
|-----------|----------------------------------------------------------------------------------------------------------------------|
| DEBUG     | Local/staging diagnostics; production only temporarily with explicit approval.                                       |
| INFO      | Normal lifecycle events: startup, request completion, job success, scheduler tick summary, deployment metadata.      |
| WARNING   | Recoverable anomaly requiring attention if repeated: retry, slow query, parser fallback, nearing resource threshold. |
| ERROR     | Request/job failed, backup check failed, external dependency unavailable, unrecoverable parser/runtime error.        |
| CRITICAL  | Data integrity/recovery risk, service unavailable, database inaccessible, security-compromise indicator.             |

# 6. Metrics contract

| **Metric family** | **Examples / dimensions**                                                                                       |
|-------------------|-----------------------------------------------------------------------------------------------------------------|
| HTTP              | requests_total, request_duration_seconds, in_flight_requests; method + route template + status class            |
| Application       | domain command failures, document generation totals, bank import totals, reconciliation backlog                 |
| Jobs              | jobs_ready, jobs_running, jobs_failed, oldest_ready_age_seconds, job_duration_seconds by job_type               |
| Scheduler         | scheduler_last_tick_timestamp, schedule_runs_total, schedule_misfires_total                                     |
| Outbox            | outbox_pending, oldest_outbox_age_seconds, dispatch_failures_total                                              |
| PostgreSQL        | connections, transactions, locks, deadlocks, cache hit, DB size, long queries, replication/WAL where applicable |
| Host/containers   | CPU, memory, filesystem, inode usage, network, container restart count                                          |
| Caddy/TLS         | request status/latency; certificate expiry where relevant                                                       |
| Backup/DR         | last successful backup age, WAL archive freshness, last restore drill date/status                               |

## 6.1 Cardinality limits

- Never use user_id, participant_id, trainer_id, enrollment_id, free-text error message or bank reference as Prometheus labels.

- Allowed labels are low-cardinality controlled values such as service, environment, route template, method, status class and job_type.

- Any new label with unbounded cardinality requires explicit observability review.

# 7. Health and readiness endpoints

| **Endpoint**    | **Purpose**         | **Rules**                                                                                        |
|-----------------|---------------------|--------------------------------------------------------------------------------------------------|
| /health/live    | Process liveness    | Returns 200 when process event loop/runtime is alive. No DB query.                               |
| /health/ready   | Traffic readiness   | Checks required dependencies such as DB connectivity and migration compatibility. Short timeout. |
| /health/version | Release diagnostics | Returns safe version/build identifiers; no secrets or environment dump.                          |

- Health endpoints are available only on the internal service network/VPN path and must not expose configuration values.

- Readiness failure removes service from healthy operation but does not trigger automatic data-changing repair.

- Database migration mismatch is a readiness blocker after deployment.

# 8. Dashboards

| **Dashboard**       | **Minimum panels**                                                                                           |
|---------------------|--------------------------------------------------------------------------------------------------------------|
| Platform overview   | availability, request rate, p95 latency, 5xx rate, active users/sessions, release version, host CPU/RAM/disk |
| API                 | latency by route group, error rate, DB time, slow requests, auth failures, concurrency conflicts             |
| Background jobs     | READY/RUNNING/FAILED counts, oldest job age, duration by type, retries, stale leases                         |
| Scheduler / outbox  | last tick, misfires, outbox pending/age, dispatch errors                                                     |
| PostgreSQL          | connections, lock waits, deadlocks, long-running queries, DB size/growth, disk                               |
| Bank import         | imports processed/failed, duplicate detection, unmatched transactions, parser failures                       |
| Documents           | generation success/failure, queue time, render duration, storage errors                                      |
| Backup & DR         | backup age, WAL freshness, repository status, restore drill date/result                                      |
| Security operations | login failures, access denials, session revocations, suspicious rate spikes; no sensitive payloads           |

Dashboards show technical state; they do not replace Process C financial reports or AuditEvent history.

# 9. Alerting policy

| **Severity**  | **Meaning**                                                                                       | **Response expectation**                                                |
|---------------|---------------------------------------------------------------------------------------------------|-------------------------------------------------------------------------|
| P1 — Critical | Service unavailable, suspected data corruption/compromise, DB inaccessible, backup chain unusable | Immediate human action; stop risky writes if integrity is uncertain.    |
| P2 — High     | Major degradation, repeated 5xx, critical job backlog, disk near exhaustion, backup stale         | Respond promptly during support window; escalate if threshold persists. |
| P3 — Medium   | Non-critical job failures, growing queue, warning resource trend, repeated parser/import failures | Investigate within normal operations cadence.                           |
| P4 — Info     | Maintenance reminder, capacity trend, non-actionable status                                       | Dashboard/ticket only; no paging.                                       |

## 9.1 Baseline alert rules

- Production readiness check fails for \> 2 consecutive checks or \> 3 minutes.

- HTTP 5xx rate \> 5% for 5 minutes with minimum request volume threshold.

- p95 latency exceeds route-class threshold for 10 minutes.

- PostgreSQL unavailable, connection pool exhausted, deadlocks spike or long lock wait exceeds threshold.

- Filesystem \> 80% warning; \> 90% high severity; inode exhaustion uses equivalent thresholds.

- Critical background job oldest age \> 5 minutes or FAILED count increases repeatedly.

- Scheduler last successful tick older than 2 minutes.

- Outbox oldest pending event exceeds configured threshold.

- Backup/WAL freshness violates document 17 policy.

- Container restart loop or host memory pressure persists.

- Internal TLS certificate expiry enters warning window where applicable.

## 9.2 Alert quality rules

- Every alert has a concise title, severity, affected service, current value, threshold and runbook link.

- Alerts must be actionable. If no human action is expected, the signal belongs on a dashboard rather than as an alert.

- Alert storms must be grouped/deduplicated; one root failure must not generate dozens of independent notifications.

- Alert acknowledgements and incident ownership are recorded outside ephemeral chat history.

# 10. Incident response and runbooks

<img src="assets/18/media/image6.png" style="width:6.8in;height:3.06in" />

1.  Detect and capture the initial signal, timestamp, affected environment and first known user/business impact.

2.  Assign severity and a single incident owner. Create an incident record for P1/P2 events.

3.  Triage using dashboards, logs, release history, AuditEvent and recent operational changes.

4.  Mitigate first: stop harmful writes, pause a job schedule, roll back a release, enter maintenance mode or isolate a failing dependency as appropriate.

5.  Recover service using approved deployment/backup runbooks. Do not improvise destructive database actions.

6.  Verify technical health and relevant business invariants before declaring recovery.

7.  Complete a post-incident review with root cause, contributing factors, missed signals and concrete follow-up actions.

## 10.1 Incident record minimum fields

| **Field**        | **Required content**                                                     |
|------------------|--------------------------------------------------------------------------|
| Incident ID      | Stable identifier, e.g. INC-2026-004                                     |
| Severity / owner | P1–P4 and accountable operator                                           |
| Timeline         | Detection, mitigation, recovery, closure timestamps                      |
| Impact           | Affected services/processes and known data impact                        |
| Evidence         | Dashboard/log links, request/job IDs, release ID, relevant audit entries |
| Recovery action  | Rollback, restart, restore, schedule pause, configuration fix, etc.      |
| Follow-up        | Action owner + due date; test/alert/runbook changes                      |

# 11. Day-to-day operations

## 11.1 Daily checks

- Platform dashboard has no unresolved P1/P2 alerts.

- Background job and outbox queues are within normal age/size limits.

- Scheduler heartbeat is current.

- Backup freshness is healthy.

- Disk, memory and database capacity have safe headroom.

## 11.2 Weekly checks

- Review recurring warnings/errors and create fixes rather than normalizing noise.

- Review failed jobs/imports/documents and ensure business operators resolved the underlying records.

- Review storage growth and PostgreSQL table/index growth.

- Confirm staging and production release versions are known and documented.

- Review privileged access changes and disabled/unused accounts.

## 11.3 Monthly checks

- Apply planned OS/container dependency security updates after staging verification.

- Review SLO performance, capacity trend, alert effectiveness and top recurring incident causes.

- Review observability retention/cost/storage usage.

- Verify runbooks still match current deployment scripts and service names.

- Confirm next restore drill / certificate / key-rotation obligations.

# 12. Maintenance and change operations

Normal maintenance is a controlled production change. It follows the deployment specification and must leave evidence of who changed what, when and which release/configuration became active.

## 12.1 Maintenance mode

- Maintenance mode blocks new write operations while preserving read-only diagnostic access where safe.

- Use it for risky migrations, corruption investigation, restore/reconciliation and selected incident mitigation.

- The UI displays a clear internal maintenance banner; API returns a stable maintenance error code for blocked mutations.

- Entering/leaving maintenance mode is an audited privileged action.

## 12.2 Operational change record

| **Attribute** | **Requirement**                                            |
|---------------|------------------------------------------------------------|
| Change        | What is being changed and why                              |
| Owner         | Named operator/release owner                               |
| Risk          | Low / medium / high and affected components                |
| Pre-check     | Health + backup/recovery point where required              |
| Execution     | Exact script/release/configuration                         |
| Rollback      | Documented rollback/recovery path                          |
| Post-check    | Health, smoke tests and critical business invariant checks |

# 13. Capacity and performance management

- Capacity decisions are based on trends, not only emergency thresholds.

- Track PostgreSQL size, document storage growth, log storage, CPU, memory, disk and job throughput monthly.

- Sustained \> 70% resource utilization during normal peak periods triggers capacity review before 80–90% operational alerts.

- Slow query review uses PostgreSQL statistics and sampled query timing; raw sensitive SQL parameters are never logged.

- Load/performance tests from document 15 are repeated before significant workload or architecture changes.

## 13.1 Scaling order for v0.1

8.  Tune queries/indexes and remove avoidable work.

9.  Increase host resources if cost-effective.

10. Separate PostgreSQL to a dedicated/managed host if database pressure or reliability requires it.

11. Scale web/API/worker containers independently only when metrics justify it.

12. Introduce more complex distributed infrastructure only after measured need.

# 14. Observability retention and privacy

| **Data**                  | **Default retention**                          | **Notes**                                                      |
|---------------------------|------------------------------------------------|----------------------------------------------------------------|
| Prometheus metrics        | 30 days online                                 | May be extended if storage remains small; no PII labels.       |
| Loki operational logs     | 30 days online                                 | Longer retention only for active incident/legal/security need. |
| Incident records          | Per internal operations policy                 | Contain references, not copied sensitive payloads.             |
| AuditEvent                | Defined by domain/legal retention              | Not governed by Loki log retention.                            |
| Grafana dashboards/config | Version-controlled/provisioned where practical | Recoverable from Git/config backup.                            |

- Production log access is restricted to authorized operational roles over VPN.

- Debug logging in production is time-bounded and disabled after investigation.

- Exporting logs to third-party services requires a separate privacy/security review and data-processing decision.

- Operational telemetry is excluded from normal user-facing exports.

# 15. Operations access and security

- Grafana, Prometheus and Loki are not exposed to the public internet. Access is through VPN/admin network only.

- Grafana authentication uses approved internal identities/accounts and least-privilege roles.

- Prometheus/Loki administrative endpoints are not directly available to ordinary application users.

- SSH administration uses individual keys, no shared passwords, and follows document 09.

- Operational dashboards must not become a bypass around RBAC/data-masking rules.

- A compromised observability credential must not provide database write credentials or backup repository delete credentials.

## 15.1 Monitoring-stack secrets

Credentials for Grafana, collectors and notification channels are managed through the same secrets discipline as other production credentials. They are never embedded in dashboards, Compose files committed to Git, or application logs.

# 16. Notification channels

The concrete notification provider may change without changing alert semantics. The alert manager must support at least one primary and one fallback human notification path.

| **Channel**              | **Use**                                                                        |
|--------------------------|--------------------------------------------------------------------------------|
| Primary                  | Team email / approved chat / mobile notification for P1–P3 depending severity. |
| Fallback                 | Secondary operator/contact path for unacknowledged P1/P2 alerts.               |
| Ticket / incident record | Durable ownership, timeline and follow-up; not replaced by chat messages.      |

- Notification payloads contain no EGN/LNCH, full IBAN, document bodies or secrets.

- P1/P2 acknowledgement/escalation timing is configured in the operational runbook.

- Alert routing is tested during staging/operational drills.

# 17. Application/API additions

Observability is primarily external infrastructure, but the application exposes a small set of safe operational contracts.

| **Contract**        | **Behavior**                                                                   |
|---------------------|--------------------------------------------------------------------------------|
| GET /health/live    | Liveness only.                                                                 |
| GET /health/ready   | Dependency/readiness status with generic component names and no secrets.       |
| GET /health/version | Release/build metadata safe for operators.                                     |
| GET /metrics        | Prometheus format; internal network only; no PII labels.                       |
| Request middleware  | Generate/propagate request_id, timing, safe structured request completion log. |
| Job context         | Propagate job_id / originating request_id where available.                     |

## 17.1 Recommended code modules

> backend/shared/observability/  
> logging.py  
> metrics.py  
> middleware.py  
> health.py  
> correlation.py  
>   
> backend/shared/observability/ (worker/scheduler additions)  
> jobs.py  
> correlation.py  
>   
> infra/observability/  
> prometheus/  
> loki/  
> alloy/  
> grafana/  
> provisioning/  
> dashboards/  
> alerts/

# 18. Docker/operations topology

| **Container / service**  | **Network exposure**                                        | **Persistent data**                                     |
|--------------------------|-------------------------------------------------------------|---------------------------------------------------------|
| grafana                  | VPN/admin proxy only                                        | Grafana DB/config as volume or fully provisioned config |
| prometheus               | Internal only                                               | TSDB volume                                             |
| loki                     | Internal only                                               | Log chunks/index volume                                 |
| alloy                    | Internal/host collector privileges as explicitly configured | Minimal/no durable state                                |
| node_exporter / cAdvisor | Internal metrics only                                       | None                                                    |
| postgres_exporter        | Internal metrics only; least-privilege DB monitoring user   | None                                                    |

The observability stack is added as an explicit Compose profile or production Compose extension. Monitoring containers have resource limits and must not starve PostgreSQL/API during a failure storm.

# 19. Operational testing

- CI verifies that health endpoints and metrics endpoint expose expected contracts without sensitive data.

- Staging smoke test confirms dashboards receive API/worker/scheduler metrics and logs.

- Synthetic failure tests verify alerts for API unavailability, job backlog, scheduler staleness and disk/DB thresholds where safely simulatable.

- Log redaction tests assert that known PII/secret patterns do not appear in structured logs.

- Incident drill validates alert → owner → runbook → mitigation → verification → review workflow.

- Backup/DR alerting is exercised together with restore drills from document 17.

# 20. Acceptance criteria

- A production request can be correlated from HTTP access through API logs and any resulting background job by request_id/job_id without exposing sensitive payloads.

- Grafana shows platform, API, jobs, scheduler/outbox, PostgreSQL, host, backup and bank/document operational dashboards.

- Critical failures generate actionable alerts with severity, value, threshold and runbook link.

- No Prometheus metric label contains user/entity identifiers with unbounded cardinality or personal data.

- Operational logs do not contain passwords, tokens, EGN/LNCH or full IBAN in tested paths.

- Monitoring failure does not block core business transactions.

- P1/P2 incidents have durable incident records and post-incident follow-up.

- Maintenance mode is auditable and prevents unsafe writes while allowing required diagnostics.

- Capacity trends can be reviewed monthly from retained metrics.

- Observability services are accessible only through internal/VPN network paths.

# 21. Implementation order

13. Implement request/job correlation IDs and structured JSON logging in API, worker and scheduler.

14. Add /health/live, /health/ready, /health/version and /metrics contracts.

15. Instrument API, job queue, scheduler/outbox and key business technical counters with low-cardinality Prometheus metrics.

16. Add Prometheus, Loki, Alloy and Grafana containers/configuration to staging infrastructure.

17. Provision baseline dashboards and alert rules from version-controlled files.

18. Add host/container/PostgreSQL exporters and backup freshness integration.

19. Implement log redaction tests and observability contract tests in CI.

20. Create incident/runbook templates and maintenance-mode operational procedure.

21. Run first staging failure drill and tune noisy/non-actionable alerts.

22. Enable production monitoring and establish weekly/monthly operations reviews.

# 22. First executable milestone

The first milestone is intentionally end-to-end and observable:

> 1\. Start staging web + api + db + worker + scheduler  
> 2. Start Prometheus + Loki + Alloy + Grafana  
> 3. Call one API endpoint with a generated request_id  
> 4. Verify structured completion log appears in Loki  
> 5. Verify request counter + latency histogram appear in Prometheus  
> 6. Trigger one background job and correlate it by job_id/request_id  
> 7. Stop the API container  
> 8. Verify readiness alert fires and dashboard shows impact  
> 9. Restart API and verify alert resolves  
> 10. Confirm no sensitive test values appear in logs/metrics

Completion of this milestone proves the operational signal path, not just individual components.

# 23. Relationship to other specifications

| **Document**                      | **Operational dependency**                                                    |
|-----------------------------------|-------------------------------------------------------------------------------|
| 06 — Shared Application Contracts | Error model, correlation/idempotency conventions and shared runtime behavior. |
| 09 — Security & Privacy           | PII/secret redaction, access controls, VPN and secure logging requirements.   |
| 13 — Bank Import & Reconciliation | Import/reconciliation metrics and failure visibility.                         |
| 14 — Background Jobs & Scheduler  | Queue, lease, scheduler and outbox metrics/alerts.                            |
| 15 — Test Plan & Quality Gates    | Observability tests, failure injection and release gates.                     |
| 16 — Deployment & Docker          | Container/network topology and deployment runbooks.                           |
| 17 — Backup, Restore & DR         | Backup freshness alerts, restore drill evidence and recovery monitoring.      |

**END OF SPECIFICATION — 18 OBSERVABILITY & OPERATIONS v0.1**
