**14 — BACKGROUND JOBS & SCHEDULER**

**Worker execution, retries, scheduling, outbox и operational automation**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                                          |
|----------------------|---------------------------------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                                                   |
| Статус               | Baseline за implementation                                                                                                            |
| Дата                 | 23.09.2026                                                                                                                            |
| Архитектура          | PostgreSQL-backed queue + Python worker + single-active scheduler; без Redis/Kafka в v0.1.                                            |
| Родителски документи | 01 Architecture; 06 Shared Contracts; 07 DB; 08 API; 10 Documents; 13 Bank Reconciliation.                                            |
| Основен принцип      | At-least-once execution + idempotent handlers + persistent jobs. Scheduler само enqueue-ва; worker изпълнява.                         |
| Operational boundary | Application scheduler управлява business/application jobs. Database backup, OS updates и host maintenance остават извън приложението. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Ключово решение<br />
</strong>В v0.1 не добавяме Celery/Redis само заради queueing. PostgreSQL вече е system of record и предоставя достатъчно надежден job queue чрез persistent rows, row locking и FOR UPDATE SKIP LOCKED. Архитектурата остава лесна за backup и deployment на собствен сървър.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел и граници**

Този документ определя как приложението изпълнява дълги, повторяеми и отложени задачи извън HTTP request thread. Той конкретизира BackgroundJob contract от 06/07, async API semantics от 08, document generation от 10 и bank import pipeline от 13. Бизнес правилата на Process A/B/C не се дублират тук.

## **1.1 В обхвата**

- Persistent DB-backed job queue и worker claim protocol.

- Job lifecycle, heartbeat, timeout, retry, manual retry и cooperative cancellation.

- Transactional outbox dispatch след commit.

- Single-active scheduler за recurring/one-time application schedules.

- Deterministic schedule fire keys и защита от duplicate enqueue.

- Job handler interface, progress/result contract и resource limits.

- Observability, audit, privacy, operational recovery и test strategy.

## **1.2 Извън обхвата**

- Host-level PostgreSQL backups, OS patching, Docker image cleanup и TLS renewal orchestration — това е Deployment/Operations scope.

- Distributed event streaming/Kafka и external message broker — не са нужни за v0.1.

- Потребителски email/SMS notification subsystem — не се въвежда без отделен продуктово-правен дизайн.

- Изчисляване на данъци/осигуровки — 11 Legal Rules остава source of truth.

# **2. Runtime архитектура**

<img src="assets/14/media/image1.png" style="width:6.75in;height:1.13997in" />

*Фигура 1. API, scheduler и много worker процеси използват една persistent PostgreSQL queue.*

API никога не изпълнява тежък render/import/export вътре в HTTP transaction. То записва persistent intent (BackgroundJob или OutboxEvent) и връща 202, когато резултатът е асинхронен. Worker-ите могат да бъдат 1 или N; claim-ването е concurrency-safe чрез row locking.

## **2.1 Docker services**

| **Service** | **Брой в v0.1**                    | **Отговорност**                                                    |
|-------------|------------------------------------|--------------------------------------------------------------------|
| web         | 1                                  | Next.js UI; polling на jobs; никога не изпълнява background logic. |
| api         | 1+                                 | Django/DRF; commands/queries; създава job/outbox intent.              |
| worker      | 1 initially; horizontally scalable | Claim/execute jobs; heartbeat; files/import/export.                |
| scheduler   | 1 active leader                    | Enqueue recurring/one-time due jobs; не изпълнява handler logic.   |
| postgres    | 1 managed/self-hosted primary      | Queue, schedules, outbox, audit и domain data.                     |
| caddy       | 1                                  | HTTPS/reverse proxy; няма job responsibility.                      |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Separation of concerns<br />
</strong>Scheduler решава КОГА да бъде създаден job. Worker решава КАК да изпълни job-а. API/Domain решават ДАЛИ операцията е позволена.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Непроменими инварианти**

| **ID**     | **Инвариант**                                               | **Implementation consequence**                                               |
|------------|-------------------------------------------------------------|------------------------------------------------------------------------------|
| JOB-INV-01 | Job е persistent преди execution.                           | Няма fire-and-forget thread/task без DB record за business-significant work. |
| JOB-INV-02 | Execution semantics са at-least-once.                       | Всеки handler е idempotent и може безопасно да стартира повторно.            |
| JOB-INV-03 | Claim е exclusive за lease периода.                         | SELECT ... FOR UPDATE SKIP LOCKED + locked_by/heartbeat.                     |
| JOB-INV-04 | Domain mutation минава през application/domain services.    | Worker не прави ad-hoc SQL state transition.                                 |
| JOB-INV-05 | Transient failure се retry-ва; domain/permanent failure не. | Stable error taxonomy управлява retry policy.                                |
| JOB-INV-06 | Scheduler fire е idempotent.                                | schedule_id + scheduled_for генерират deterministic idempotency key.         |
| JOB-INV-07 | External I/O не държи long DB locks.                        | Файлов render/import/export извън transaction; commit-ите са кратки.         |
| JOB-INV-08 | Job payload няма secrets/high-sensitive plaintext.          | IDs/refs вместо ЕГН, full IBAN, tokens или raw bank rows.                    |
| JOB-INV-09 | FAILED job не изчезва.                                      | Историята и stable error_code остават за audit/ops.                          |
| JOB-INV-10 | Infrastructure backup не зависи от app scheduler.           | Backup/restore има отделен operational mechanism.                            |

# **4. Job taxonomy**

| **job_type**             | **Trigger**                             | **Result**                      | **Default class** |
|--------------------------|-----------------------------------------|---------------------------------|-------------------|
| DOCUMENT_GENERATE        | User/domain command                     | GeneratedDocument / StoredFile  | interactive       |
| BANK_IMPORT              | File upload command                     | BankImportBatch                 | interactive-heavy |
| BANK_MATCH_SUGGEST       | After successful import / manual retry  | Suggestion/read-model refresh   | normal            |
| ACCOUNTING_EXPORT        | Export generation command               | AccountingExportRun artifact    | interactive-heavy |
| ANNUAL_PACK              | Manual annual pack command              | GeneratedDocument/ZIP           | heavy             |
| REPORTING_SNAPSHOT_BUILD | Period validation/lock flow             | Snapshot/read model             | normal            |
| COMPLIANCE_PREPARE       | Explicit compliance preparation command | ComplianceBatch                 | normal            |
| DEADLINE_SCAN            | Scheduler                               | Operational findings only       | maintenance       |
| RECONCILIATION_SCAN      | Scheduler/manual                        | ReconciliationIssue rows        | maintenance       |
| TEMP_FILE_CLEANUP        | Scheduler                               | Cleanup counters                | maintenance       |
| SESSION_CLEANUP          | Scheduler                               | Deleted/expired session count   | maintenance       |
| RETENTION_CLEANUP        | Scheduler + approved policy             | Deletion/anonymization counters | maintenance       |

Конкретен job_type може да бъде добавен само с: handler contract, idempotency key strategy, timeout, retry class, permission/trigger source, result contract и tests.

# **5. BackgroundJob state machine**

<img src="assets/14/media/image2.png" style="width:6.7in;height:2.71436in" />

*Фигура 2. Canonical job lifecycle.*

## **5.1 State rules**

| **State** | **Meaning**                                       | **Allowed exit**                                |
|-----------|---------------------------------------------------|-------------------------------------------------|
| QUEUED    | Persistent, eligible когато available_at \<= now. | RUNNING или CANCELLED.                          |
| RUNNING   | Claimed by one worker lease; heartbeat active.    | SUCCEEDED, FAILED, QUEUED(retry), CANCELLED.    |
| SUCCEEDED | Handler completed and result committed.           | Terminal.                                       |
| FAILED    | Permanent failure или max_attempts exhausted.     | Manual retry → QUEUED if eligible.              |
| CANCELLED | Execution must not continue/create new effects.   | Terminal; new manual command creates a new job. |

## **5.2 Attempt semantics**

attempt_count се increment-ва атомарно при claim за execution attempt. Manual retry на FAILED не изтрива history; status се връща QUEUED, available_at се задава, а attempt_count остава исторически. Ако продуктово искаме отделна retry lineage, нов job може да носи retry_of_job_id — optional v0.2 enhancement.

# **6. Queue claim algorithm**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>BEGIN;<br />
SELECT id<br />
FROM app.background_jobs<br />
WHERE status = 'QUEUED'<br />
AND available_at &lt;= now()<br />
AND queue_name = :queue<br />
ORDER BY priority DESC, available_at ASC, created_at ASC<br />
FOR UPDATE SKIP LOCKED<br />
LIMIT 1;<br />
<br />
UPDATE app.background_jobs<br />
SET status='RUNNING', locked_by=:worker_id,<br />
locked_at=now(), heartbeat_at=now(), started_at=COALESCE(started_at, now()),<br />
attempt_count=attempt_count+1<br />
WHERE id=:id;<br />
COMMIT;</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **6.1 Claim rules**

- Ако няма row, worker sleep-ва кратък configurable interval с jitter, напр. 500–1500 ms.

- Worker никога не държи transaction от claim до края на handler execution.

- Priority не трябва да гладува maintenance jobs; scheduler/queue policy може да reserve-ва capacity или да използва отделни queue_name стойности.

- В v0.1 queue_name може да бъде interactive / default / maintenance. Един worker може да слуша повече от една queue.

## **6.2 Default priority**

| **Priority** | **Examples**                                       | **Intent**                   |
|--------------|----------------------------------------------------|------------------------------|
| 100 HIGH     | User-awaited document, bank import started from UI | Shorter perceived latency.   |
| 50 NORMAL    | Matching, export, snapshot, compliance preparation | Default business work.       |
| 10 LOW       | Cleanup, scans, retention                          | Не блокира interactive work. |

# **7. Worker lifecycle, lease и heartbeat**

1\. Worker registers stable worker_id = host/container identity + process UUID.

2\. Claim job atomically and load sanitized payload.

3\. Validate handler exists and job_type version is supported.

4\. Start heartbeat loop; default every 30 seconds for jobs expected \>30 s.

5\. Execute handler outside claim transaction. Handler checkpoints only through well-defined service calls.

6\. Commit result pointer + result_payload_json (sanitized) + SUCCEEDED atomically.

7\. On exception classify error; transient → schedule retry; permanent → FAILED.

8\. Always release temp resources; never delete final artifacts on generic cleanup.

## **7.1 Lease defaults**

| **Setting**         | **Baseline**     | **Notes**                                                              |
|---------------------|------------------|------------------------------------------------------------------------|
| heartbeat_interval  | 30 s             | Per handler may be shorter; must be \< stale threshold/2.              |
| stale_threshold     | 120 s            | RUNNING + old heartbeat is considered abandoned candidate.             |
| claim_poll_interval | 0.5–1.5 s jitter | Avoid synchronized polling.                                            |
| graceful_shutdown   | 60 s             | Stop claiming; finish/cooperatively checkpoint current job where safe. |
| default_timeout     | 15 min           | Handler-specific override required for known heavy jobs.               |

# **8. Retry policy и error classification**

## **8.1 Error classes**

| **Class**                  | **Examples**                                                                                   | **Retry?**                                               |
|----------------------------|------------------------------------------------------------------------------------------------|----------------------------------------------------------|
| TRANSIENT                  | Temporary file lock, brief DB connection loss, converter process crash, temporary storage I/O. | Да.                                                      |
| RATE_LIMIT / EXTERNAL_TEMP | Future external integration returns retryable status.                                          | Да, respect Retry-After if present.                      |
| DOMAIN_VALIDATION          | State no longer allows action, missing prerequisite, stale source revision.                    | Не.                                                      |
| PERMANENT_INPUT            | Unsupported bank format, invalid template, corrupt source file.                                | Не, until operator changes input/config.                 |
| SECURITY                   | Permission/scope violation, malware/quarantine.                                                | Не; security/audit path.                                 |
| BUG/UNKNOWN                | Unhandled exception.                                                                           | At most conservative limited retry; then FAILED + alert. |

## **8.2 Backoff**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>delay = min(max_delay, base_delay * 2^(attempt-1)) + random_jitter<br />
<br />
Baseline: base_delay=30s, max_delay=30m.<br />
Per-job policy may override max_attempts and timeout.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Job class**     | **max_attempts baseline** | **Timeout baseline** |
|-------------------|---------------------------|----------------------|
| DOCUMENT_GENERATE | 3                         | 5 min                |
| BANK_IMPORT       | 3                         | 15 min               |
| ACCOUNTING_EXPORT | 3                         | 20 min               |
| ANNUAL_PACK       | 2                         | 30 min               |
| SCANS/CLEANUP     | 3                         | 10 min               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No blind retry<br />
</strong>Ако handler вече е създал domain artifact, следващият attempt първо търси existing result чрез idempotency key/source revision. Retry не означава „изпълни от нулата без проверка“.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. Idempotency и at-least-once execution**

Exactly-once execution не се обещава. Системата гарантира at-least-once attempt semantics и exactly-once business effect чрез idempotency/invariants. Това е по-надеждният contract при process crash между външно I/O и DB update.

## **9.1 Handler key examples**

| **Job**             | **Deterministic business key**                                                                |
|---------------------|-----------------------------------------------------------------------------------------------|
| DOCUMENT_GENERATE   | company + document_type + source_type/id + source_revision + template_version + output_format |
| BANK_IMPORT         | bank_account + source_checksum + parser_version                                               |
| ACCOUNTING_EXPORT   | reporting_period_revision + export_profile_version + source_snapshot/hash                     |
| ANNUAL_PACK         | company + year + source revision set + pack profile version                                   |
| DEADLINE_SCAN       | company + local_date + scan_version                                                           |
| RECONCILIATION_SCAN | company + local_date/time bucket + scan_version                                               |

# **10. Transactional outbox**

<img src="assets/14/media/image3.png" style="width:6.6in;height:0.59559in" />

*Фигура 3. Domain mutation и async intent са атомарни чрез outbox.*

Когато async work е consequence от успешен domain command, BackgroundJob не трябва да се създава чрез best-effort network call след commit. Domain transaction записва OutboxEvent в същия commit. Dispatcher обработва PENDING events и enqueue-ва съответния BackgroundJob idempotently.

## **10.1 Dispatcher contract**

- Чете PENDING/available events с FOR UPDATE SKIP LOCKED.

- Използва deterministic idempotency key от event_id или business key.

- Създава/намира BackgroundJob, след което маркира event DISPATCHED в кратка transaction.

- Crash между job creation и event mark е безопасен заради idempotent enqueue.

- Poison event след max attempts се маркира FAILED и става видим в operations view; не се губи.

# **11. Scheduler design**

<img src="assets/14/media/image4.png" style="width:6.6in;height:0.62169in" />

*Фигура 4. Само един scheduler leader enqueue-ва даден scheduled fire.*

## **11.1 Single-active leader**

Може да има повече от един scheduler container за failover, но само един държи PostgreSQL advisory lock за scheduler leadership. Ако leader умре, друг instance придобива lock и продължава. Това избягва external coordination service.

## **11.2 Time model**

- Всички timestamps в DB са UTC timestamptz.

- Company пази IANA timezone (напр. Europe/Sofia) за local business deadlines.

- Cron/recurring definition се интерпретира в schedule timezone, но scheduled_for и next_run_at се пазят като UTC instants.

- DST ambiguity се разрешава детерминистично чрез library policy; един scheduled local occurrence не трябва да fire-не два пъти.

## **11.3 Misfire policy**

| **Policy**       | **Use**                                                    | **Behavior**                                                                       |
|------------------|------------------------------------------------------------|------------------------------------------------------------------------------------|
| SKIP             | Maintenance jobs, ако пропуснатият run вече няма стойност. | Advance to next occurrence; record misfire metric.                                 |
| RUN_ONCE         | Deadline/reconciliation scans.                             | След възстановяване enqueue exactly one catch-up run for latest missed occurrence. |
| CATCH_UP_LIMITED | Rare periodic snapshots if required.                       | Enqueue max N missed runs; never unbounded replay.                                 |

# **12. Scheduled job catalog v0.1**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Важно<br />
</strong>Това са application schedules, не правни крайни срокове hard-coded в cron. Legal deadlines се извличат от 11 LegalRuleSet; scheduler стартира scanner, който намира какво реално е due.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Schedule code**   | **Baseline cadence**       | **Job**                | **Misfire** | **Purpose**                                                                  |
|---------------------|----------------------------|------------------------|-------------|------------------------------------------------------------------------------|
| STALE_JOB_RECOVERY  | every 1 min                | internal recovery loop | RUN_ONCE    | Recover abandoned RUNNING leases safely.                                     |
| DEADLINE_SCAN       | daily 06:15 company local  | DEADLINE_SCAN          | RUN_ONCE    | Find approaching/overdue compliance and workflow deadlines.                  |
| RECONCILIATION_SCAN | daily 06:30 company local  | RECONCILIATION_SCAN    | RUN_ONCE    | Create/update reconciliation issues, not financial allocations.              |
| TEMP_FILE_CLEANUP   | hourly at minute 17        | TEMP_FILE_CLEANUP      | SKIP        | Delete expired private temp files only.                                      |
| SESSION_CLEANUP     | daily 03:00 server/UTC     | SESSION_CLEANUP        | SKIP        | Remove expired/revoked session rows per retention.                           |
| RETENTION_CLEANUP   | daily 03:30 company/system | RETENTION_CLEANUP      | RUN_ONCE    | Apply approved retention policy; never delete immutable audit facts blindly. |
| OUTBOX_DISPATCH     | continuous loop, not cron  | dispatcher             | n/a         | Dispatch pending outbox events with short polling/backoff.                   |

## **12.1 Intentionally NOT scheduled automatically**

- Bank imports — require a provided statement file or future explicit bank connector.

- Document generation — triggered by user/domain command.

- Accounting exports and annual packs — explicit approval/on-demand in v0.1.

- LegalRuleSet activation/change — manual reviewed operation.

- D1/D6/чл.55/чл.73 submission — preparation may be automated, actual submission remains explicit until separate integration design.

- Backups — infrastructure scheduler/systemd/backup agent, not application BackgroundJob.

# **13. Job handler contract**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>class JobHandler(Protocol):<br />
job_type: str<br />
handler_version: str<br />
timeout_seconds: int<br />
retry_policy: RetryPolicy<br />
<br />
def execute(self, ctx: JobContext, payload: dict) -&gt; JobResult:<br />
# 1. re-load current state by IDs<br />
# 2. validate idempotency/current source revision<br />
# 3. perform external/heavy work without long DB locks<br />
# 4. commit result through application service<br />
# 5. return sanitized result pointer/counters<br />
...<br />
<br />
JobResult { result_type?, result_id?, result_payload_json? }</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **13.1 Handler rules**

- Payload съдържа stable IDs, versions и parameters; не serialized ORM objects.

- Handler re-load-ва authoritative data at execution time and проверява expected source revision.

- Handler version се записва/логва за reproducibility на генератори и parsers.

- Progress update е best-effort и никога не е business source of truth.

- Handler може да създава temp files само в private job directory; cleanup е задължителен.

- Handler не получава user session cookie/token; използва requested_by actor context за audit, не impersonation credentials.

# **14. Cancellation, timeout и stale recovery**

## **14.1 Cancellation**

QUEUED job може да бъде CANCELLED атомарно преди claim. RUNNING cancellation е cooperative: API записва cancel_requested_at; handler проверява флага между safe checkpoints. Не се убива process по начин, който може да остави half-written artifact/domain state.

## **14.2 Timeout**

Worker контролира handler timeout. При timeout се прекратява external subprocess, temp resources се cleanup-ват, а job се класифицира transient/permanent според handler policy. DB transaction не трябва да остава open през целия timeout window.

## **14.3 Stale recovery**

1\. Find RUNNING jobs with heartbeat_at \< now - stale_threshold.

2\. Acquire row lock and verify worker lease is still stale.

3\. If handler is retry-safe and attempts remain: set QUEUED + available_at with recovery backoff.

4\. Otherwise mark FAILED with JOB_WORKER_LOST / JOB_STALE_MAX_ATTEMPTS.

5\. Never infer SUCCEEDED solely because an artifact file exists; handler idempotency check resolves existing result.

# **15. Progress, result и error contract**

| **Field**              | **Rule**                                                                                           |
|------------------------|----------------------------------------------------------------------------------------------------|
| progress_percent       | Nullable 0–100; monotonic within one attempt where possible; informational only.                   |
| result_type/result_id  | Pointer to canonical created domain/resource row; preferred over duplicating data.                 |
| result_payload_json    | Small sanitized counters/summary; no binary, no secrets, no full PII.                              |
| last_error_code        | Stable machine code only.                                                                          |
| error details          | Operational logs/trace with redaction; API returns stable safe error envelope.                     |
| started_at/finished_at | Set once per logical job; attempt timing may live in logs/metrics until job_attempts table exists. |

## **15.1 Recommended stable error codes**

| **Code**              | **Meaning**                                        |
|-----------------------|----------------------------------------------------|
| JOB_HANDLER_NOT_FOUND | Unsupported job_type/handler version.              |
| JOB_TIMEOUT           | Execution exceeded configured timeout.             |
| JOB_TRANSIENT_IO      | Retryable storage/process I/O.                     |
| JOB_SOURCE_STALE      | Source revision changed; requires new command/job. |
| JOB_INPUT_INVALID     | Permanent payload/input problem.                   |
| JOB_WORKER_LOST       | Lease/heartbeat abandoned.                         |
| JOB_MAX_ATTEMPTS      | Retry budget exhausted.                            |
| JOB_CANCELLED         | Cooperative/queued cancellation completed.         |

# **16. Concurrency и resource controls**

## **16.1 Queue concurrency**

| **Class**   | **Initial concurrency** | **Reason**                                                  |
|-------------|-------------------------|-------------------------------------------------------------|
| interactive | 2                       | Documents/imports; good user responsiveness.                |
| default     | 2                       | Exports/matching/normal business jobs.                      |
| maintenance | 1                       | Prevent cleanup/scans from competing with interactive work. |
| heavy       | 1                       | Annual pack/large export to protect CPU/RAM.                |

Тези лимити са deployment config, не database truth. На 4 CPU / 8 GB server започваме консервативно и увеличаваме след metrics. LibreOffice/PDF conversion и XLSX generation могат да са memory-heavy и трябва да имат dedicated semaphore.

## **16.2 Fairness**

- High priority does not bypass company scope or domain prerequisites.

- Worker може да използва weighted polling между queues, за да избегне starvation.

- Един company не трябва да monopolize heavy queue; future enhancement: per-company concurrency cap.

# **17. Security и privacy**

- Job payloads пазят IDs/fingerprints, не plaintext ЕГН, IBAN, passwords, tokens или raw bank statement rows.

- BackgroundJob list/read API е company-scoped и permission-scoped.

- Worker service account има minimum DB/filesystem privileges; не е database superuser.

- Temp directories са 0700-equivalent и уникални на job; binary artifacts се преместват atomicly към managed storage.

- Command actor се пази като requested_by; scheduler/system jobs използват explicit SYSTEM actor semantics.

- Logs съдържат job_id, job_type, attempt, request/correlation IDs; PII fields се redacted-ват съгласно 09.

# **18. Observability и operations**

## **18.1 Metrics**

| **Metric**                 | **Labels / use**              |
|----------------------------|-------------------------------|
| jobs_queued                | queue, job_type               |
| job_wait_seconds           | queue, job_type               |
| job_duration_seconds       | job_type, outcome             |
| job_attempts_total         | job_type, outcome/error_class |
| job_retries_total          | job_type                      |
| job_stale_recoveries_total | job_type                      |
| scheduler_misfires_total   | schedule_code                 |
| outbox_pending_count       | event_type                    |
| outbox_oldest_age_seconds  | global/company                |
| worker_heartbeat_age       | worker_id                     |

## **18.2 Alert thresholds baseline**

- No scheduler leader \> 2 minutes in production.

- Oldest PENDING outbox \> 5 minutes.

- Interactive queue oldest wait \> 5 minutes.

- FAILED jobs \> configured threshold or repeated same error_code.

- Stale RUNNING recovery occurs repeatedly for same handler.

- Disk/temp storage \> operational threshold — handled with infrastructure monitoring too.

# **19. API и UI contract**

## **19.1 Existing canonical endpoints**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>GET /api/v1/jobs<br />
GET /api/v1/jobs/{id}<br />
POST /api/v1/jobs/{id}/retry</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **19.2 Recommended additions**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/jobs/{id}/cancel # ADMIN/area permission; idempotent<br />
GET /api/v1/job-schedules # ops/admin read-only v0.1<br />
POST /api/v1/job-schedules/{id}/run-now # optional ops command; idempotent</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Schedule definition editing през generic UI не се препоръчва във v0.1. Baseline schedules се seed-ват/configure-ват от code/migration; UI показва enabled/next_run_at/last_run status. Това намалява риска някой да изключи критичен scanner случайно.

## **19.3 Jobs screen**

- Filters: status, job_type, queue, requested_by, created date, failed only.

- Detail: progress, result link, attempts/max, safe error_code, timestamps, source/request reference.

- Actions: Retry only if FAILED + policy allows; Cancel only if QUEUED/RUNNING cooperative; no Delete.

- PII-sensitive payload fields не се визуализират директно.

# **20. Database schema delta към 07**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Предложение за migration 0009_background_scheduler<br />
</strong>07 вече има background_jobs и outbox_events. За scheduler/operations препоръчваме малък additive migration, без destructive промени.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **20.1 background_jobs additions**

| **Колона**          | **SQL тип**                          | **Причина**                                    |
|---------------------|--------------------------------------|------------------------------------------------|
| queue_name          | varchar(32) NOT NULL default default | Interactive/default/maintenance/heavy routing. |
| priority            | smallint NOT NULL default 50         | Stable claim ordering.                         |
| timeout_seconds     | integer NULL                         | Handler-specific timeout snapshot.             |
| cancel_requested_at | timestamptz NULL                     | Cooperative cancellation.                      |
| result_payload_json | jsonb NULL                           | Sanitized counters/summary.                    |
| schedule_id         | uuid NULL FK job_schedules           | Trace scheduled origin.                        |
| scheduled_for       | timestamptz NULL                     | Exact scheduled occurrence.                    |
| handler_version     | varchar(64) NULL                     | Execution reproducibility/diagnostics.         |

## **20.2 New table app.job_schedules**

| **Колона**            | **Тип**          | **Rule**                                           |
|-----------------------|------------------|----------------------------------------------------|
| id                    | uuid             | PK                                                 |
| company_id            | uuid NULL        | NULL for global maintenance schedule; FK companies |
| code                  | varchar(64)      | Unique per company/global scope                    |
| job_type              | varchar(64)      | Registered handler type                            |
| enabled               | boolean          | default true                                       |
| schedule_kind         | varchar(16)      | CRON / INTERVAL / ONE_TIME                         |
| cron_expression       | varchar(96) NULL | Validated 5-field or chosen parser contract        |
| interval_seconds      | integer NULL     | For interval schedules                             |
| run_at                | timestamptz NULL | ONE_TIME                                           |
| timezone              | varchar(64)      | IANA timezone                                      |
| misfire_policy        | varchar(24)      | SKIP/RUN_ONCE/CATCH_UP_LIMITED                     |
| max_catchup_runs      | smallint         | default 1                                          |
| payload_template_json | jsonb            | Sanitized IDs/config only                          |
| next_run_at           | timestamptz      | Indexed                                            |
| last_enqueued_at      | timestamptz NULL | Ops                                                |
| lock_version          | integer          | Optimistic admin/config changes                    |
| created_at/updated_at | timestamptz      | Audit timestamps                                   |

## **20.3 Constraints / indexes**

- UNIQUE scope for schedule code; NULL company scope handled by partial unique index.

- Index job_schedules(enabled, next_run_at).

- Index background_jobs(status, queue_name, available_at, priority DESC).

- UNIQUE partial protection for schedule occurrence, e.g. (schedule_id, scheduled_for) WHERE schedule_id IS NOT NULL.

- CHECK progress_percent 0..100; priority bounded; timeout_seconds \> 0 when set.

## **20.4 Company timezone delta**

Ако companies още няма timezone, добавя се timezone varchar(64) NOT NULL с explicit migration default/config. Business deadlines не трябва да разчитат на server timezone.

# **21. Scheduler/worker pseudo-code**

## **21.1 Scheduler tick**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>if not pg_try_advisory_lock(SCHEDULER_LOCK):<br />
sleep(); return<br />
<br />
due = select enabled schedules where next_run_at &lt;= now()<br />
for update skip locked<br />
for schedule in due:<br />
scheduled_for = schedule.next_run_at<br />
key = f'schedule:{schedule.id}:{scheduled_for.isoformat()}'<br />
ensure_background_job(schedule.job_type, key, schedule.payload, scheduled_for)<br />
schedule.next_run_at = compute_next(schedule, scheduled_for)<br />
commit</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **21.2 Worker loop**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>while healthy:<br />
job = claim_next_job(queues)<br />
if not job:<br />
sleep_with_jitter(); continue<br />
try:<br />
execute_with_heartbeat_and_timeout(job)<br />
except TransientJobError as e:<br />
requeue_with_backoff(job, e.code)<br />
except PermanentJobError as e:<br />
mark_failed(job, e.code)<br />
except Exception:<br />
classify_unknown_conservatively(job)</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **22. Testing strategy**

| **Area**             | **Minimum tests**                                                          |
|----------------------|----------------------------------------------------------------------------|
| Claim concurrency    | 2+ workers cannot claim same job; SKIP LOCKED ordering verified.           |
| Idempotent handler   | Crash/retry after artifact creation returns existing result; no duplicate. |
| Retry                | Transient error backoff; permanent error no retry; max attempts → FAILED.  |
| Heartbeat/stale      | Healthy long job not recovered; dead worker job recovered exactly once.    |
| Scheduler leader     | Two schedulers → one active enqueue source; failover works.                |
| Schedule idempotency | Same scheduled occurrence cannot create duplicate BackgroundJob.           |
| Misfire              | SKIP/RUN_ONCE/CATCH_UP_LIMITED behave deterministically after downtime.    |
| Timezone/DST         | Local schedule around DST transition fires once according to policy.       |
| Cancellation         | QUEUED cancel immediate; RUNNING cooperative; no partial business effect.  |
| Outbox               | Crash at each boundary does not lose event or duplicate business effect.   |
| Security             | Cross-company job visibility denied; payload/log redaction.                |
| Load                 | Queue wait/duration under realistic doc/import workloads on target server. |

## **22.1 Required failure-injection tests**

- Kill worker after external file generated but before success update.

- Kill scheduler after job insert but before next_run_at update.

- DB restart during handler result commit.

- LibreOffice/converter child process timeout.

- Duplicate manual Retry clicks with same Idempotency-Key.

- Outbox dispatcher crash after job creation but before event DISPATCHED.

# **23. Deployment и operational rules**

- worker и scheduler са отделни Docker services от api/web.

- Scheduler readiness = DB reachable + leadership state known; follower scheduler may be healthy without lock.

- Worker readiness = DB/storage reachable + handler registry loaded.

- On deploy: stop claim of new work, allow graceful drain window, then restart; leases recover abandoned work.

- No automatic schema migration from worker startup; migrations run as explicit deployment step.

- Use structured logs to stdout/stderr; host/container log rotation handled by deployment policy.

- BackgroundJob table is operational data, not substitute for audit log; retention can archive old terminal jobs after policy window.

# **24. Implementation order**

1\. Finalize migration 0009_background_scheduler and Company.timezone delta.

2\. Implement BackgroundJob repository + claim with SKIP LOCKED.

3\. Implement handler registry and base JobContext/JobResult contracts.

4\. Implement heartbeat, timeout, retry/backoff and stale recovery.

5\. Implement /jobs list/detail/retry/cancel API + Jobs UI.

6\. Implement first real handler: DOCUMENT_GENERATE end-to-end.

7\. Implement transactional outbox dispatcher and wire one domain event to a job.

8\. Implement BANK_IMPORT handler and verify duplicate/retry crash tests.

9\. Implement job_schedules + scheduler leader/advisory lock + one maintenance schedule.

10\. Add DEADLINE_SCAN / RECONCILIATION_SCAN after their domain query contracts are stable.

11\. Add ACCOUNTING_EXPORT/ANNUAL_PACK handlers.

12\. Add metrics/alerts/load tests and production operational runbook.

# **25. Definition of Done**

| **ID**     | **Критерий**                                                                                           |
|------------|--------------------------------------------------------------------------------------------------------|
| JOB-DOD-01 | API request thread не изпълнява heavy document/import/export work synchronously.                       |
| JOB-DOD-02 | Queue claim е concurrency-safe с persistent lease/heartbeat.                                           |
| JOB-DOD-03 | Всеки production handler има explicit idempotency strategy, timeout и retry classification.            |
| JOB-DOD-04 | Worker crash не води до lost job или duplicate business effect.                                        |
| JOB-DOD-05 | Outbox гарантира, че успешна domain transaction не губи async consequence.                             |
| JOB-DOD-06 | Scheduler има single-active leadership и deterministic occurrence key.                                 |
| JOB-DOD-07 | Timezone/misfire behavior е test-вано и не зависи от server local time.                                |
| JOB-DOD-08 | Jobs UI/API показват безопасен status/progress/result/error без PII leak.                              |
| JOB-DOD-09 | Retry/cancel/stale recovery са audit-able и не изтриват история.                                       |
| JOB-DOD-10 | Infrastructure backup/maintenance остава отделено от application scheduler.                            |
| JOB-DOD-11 | Failure-injection tests минават за document generation, bank import и outbox dispatch.                 |
| JOB-DOD-12 | Документът е достатъчен AI/разработчик да имплементира worker+scheduler без нови архитектурни решения. |

# **26. Open decisions преди production**

| **Въпрос**                      | **Baseline / какво да се реши**                                                                |
|---------------------------------|------------------------------------------------------------------------------------------------|
| Първи реален bank export        | Нужен е sample от конкретната банка за parser performance/timeouts.                            |
| Email/notifications             | Не са в scope; ако се добавят, нужен е отделен delivery/privacy contract.                      |
| Job history retention           | Да се фиксира след 09 privacy retention matrix и operational needs.                            |
| Per-company worker fairness     | Не е нужно в началото; добавя се при измерен contention.                                       |
| Direct НАП/external integration | Изисква отделен connector/retry/security design преди automated submission.                    |
| High availability scheduler     | Два scheduler containers са optional; advisory lock design го позволява без промяна на domain. |
