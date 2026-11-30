**15 — TEST PLAN & QUALITY GATES**

**Automated testing, CI gates, release confidence и regression strategy**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                                                                               |
|----------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                                                                                        |
| Статус               | Baseline за implementation и CI                                                                                                                                            |
| Дата                 | 23.09.2026                                                                                                                                                                 |
| Родителски документи | 01–14; най-вече 03/04/05 process specs, 06 shared contracts, 07 DB/migrations, 08 API, 09 security, 10 documents, 11 calculations, 12 UI, 13 bank reconciliation, 14 jobs. |
| Test philosophy      | Risk-based, deterministic, automated by default; реална PostgreSQL integration среда; critical flows имат E2E coverage.                                                    |
| Release rule         | Няма merge/release при failing mandatory gate. Flaky test не се игнорира; карантинира се временно само с issue, owner и срок.                                              |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Основен принцип<br />
</strong>Тестовете не доказват само, че кодът „работи“, а че системните инварианти от 01–14 остават верни след всяка промяна: пари не се губят/дублират, статуси не се прескачат, документи са възпроизводими, миграциите са безопасни, PII не изтича и background work е idempotent.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел и обхват**

Този документ определя единната test strategy и quality gates за приложението. Той не повтаря acceptance tests от процесните спецификации, а ги организира в изпълнима тестова система, която покрива backend, frontend, база, migrations, документи, calculation engine, банков импорт, scheduler/jobs, security и deployment readiness.

## **1.1 Цели**

- Ранно откриване на бизнес, финансови, правни и concurrency дефекти.

- Детерминистична regression защита за Process A/B/C и shared contracts.

- Проверка на DB constraints и migration safety върху реална PostgreSQL.

- Проверка на API/OpenAPI contracts и frontend/backend compatibility.

- Проверка на document rendering, checksum/versioning и file lifecycle.

- Проверка на LegalRuleSet fixtures, rounding и historical reproducibility.

- Проверка на bank deduplication/allocation и background-job idempotency.

- Security/privacy gates преди merge и release.

- Ясни критерии кога build може да стигне до staging и production.

## **1.2 Извън обхвата**

- Тестове на външния счетоводен софтуер или банковата платформа като продукт.

- Пълна penetration test програма от външен доставчик — препоръчва се преди продукционен launch, но е отделен deliverable.

- Правна сертификация на данъчните правила — acceptance на LegalRuleSet остава човешки approval process.

# **2. Test architecture и нива**

<img src="assets/15/media/image1.png" style="width:4.8in;height:8.59826in" />

*Фигура 1. Risk-based test layers. Повече тестове долу, по-малко, но критични тестове нагоре.*

| **Ниво**            | **Какво валидира**                                                                | **Среда**                            | **Скорост**     |
|---------------------|-----------------------------------------------------------------------------------|--------------------------------------|-----------------|
| Unit                | Pure domain rules, parsers, state transitions, calculation functions, validators. | No network/DB unless explicit.       | ms–seconds      |
| Integration         | Django ORM (services/selectors), constraints, transactions, API with real DB, files.      | Ephemeral PostgreSQL + temp storage. | seconds         |
| Contract            | OpenAPI, DTO schema, error codes, migration compatibility, template contracts.    | Generated artifacts + DB.            | seconds–minutes |
| E2E                 | Critical user journeys през UI/API от login до persisted outcome.                 | Staging-like stack.                  | minutes         |
| Security/Resilience | Authorization, PII masking, retry/idempotency, crash/recovery, restore.           | Isolated test/staging.               | minutes+        |
| Manual exploratory  | UX edge cases, document visual review, release sanity.                            | Staging.                             | Time-boxed      |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Забрана<br />
</strong>Не използваме SQLite като заместител на PostgreSQL за integration tests. JSONB, constraints, locking, SKIP LOCKED, advisory locks и migration behavior трябва да се валидират върху PostgreSQL.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Test environments и data isolation**

| **Environment** | **Data**                                    | **Purpose**                                  | **Rules**                                              |
|-----------------|---------------------------------------------|----------------------------------------------|--------------------------------------------------------|
| LOCAL           | Synthetic fixtures only                     | Developer fast loop.                         | May reset freely; Docker Compose/dev containers.       |
| CI              | Ephemeral synthetic DB per job              | Automated merge gates.                       | Fresh DB; migrations from zero; no shared state.       |
| STAGING         | Synthetic or explicitly anonymized fixtures | E2E, release candidate, migration rehearsal. | No production secrets/PII; production-like config.     |
| PRODUCTION      | Real data                                   | Post-deploy smoke only.                      | Read-only/low-risk smoke; never destructive test data. |

## **3.1 Test-data rules**

- Никога не копираме production ЕГН/ЛНЧ, IBAN, договори или банкови извлечения в LOCAL/CI.

- Fixtures използват synthetic identifiers, IBAN-like test values и deterministic dates.

- Случаи с encrypted fields се тестват с test-only encryption key, никога с production key.

- Всеки test сам създава нужните records или използва versioned factory/fixture; не разчита на реда на други тестове.

- Clock/timezone се инжектират или freeze-ват; tests не зависят от реалния текущ час.

# **4. Backend unit tests**

## **4.1 Domain/state-machine tests**

| **Област**        | **Задължителни сценарии**                                                                  |
|-------------------|--------------------------------------------------------------------------------------------|
| TrainerAssignment | Всеки позволен transition; всеки забранен transition; blocker/allowed_actions consistency. |
| Enrollment        | DRAFT/ACTIVE/CANCELLED/completion financial rules; cancellation/refund boundaries.         |
| ReportingPeriod   | Open/validated/locked lifecycle; snapshot immutability.                                    |
| BackgroundJob     | QUEUED→RUNNING→SUCCEEDED/FAILED/retry/cancel; stale lease recovery.                        |
| Documents         | Template activation/version pinning; finalize immutability; signed evidence linkage.       |
| BankAllocation    | Partial/split/multi-allocation totals; reversal semantics; no over-allocation.             |

## **4.2 Pure calculation tests**

Calculation Engine се тества като pure deterministic component: входният snapshot + LegalRuleSet версия трябва винаги да дава идентичен резултат. Всеки approved legal ruleset има golden fixtures.

| **Fixture group**              | **Минимум**                                                                         |
|--------------------------------|-------------------------------------------------------------------------------------|
| Recognized expenses / tax base | Boundary 0; normal amount; cents/rounding; negative input rejected.                 |
| Insurance by month             | No other insurance; other basis; maximum reached; partial cap; multi-month periods. |
| Rule boundary dates            | Day before valid_from; valid_from; valid_to; next ruleset valid_from.               |
| Q4 behavior                    | Withholding requested / not requested; date exactly at quarter boundary.            |
| Rounding                       | Half-cent/decimal edge cases; sum of lines vs totals; exact Decimal behavior.       |
| Historical replay              | Old snapshot recalculates with pinned old rule set, not current rules.              |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Money rule<br />
</strong>В tests и production парите се сравняват като Decimal/NUMERIC със зададена rounding policy. Забранени са float-based assertions за парични стойности.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **5. Database & integration tests**

## **5.1 Real PostgreSQL**

- Всеки CI integration suite стартира чист PostgreSQL instance/schema и прилага всички Django migrations от zero.

- FK, UNIQUE, CHECK и partial-index behavior се тества чрез реални INSERT/UPDATE опити.

- Optimistic concurrency/version conflicts се изпълняват с две отделни DB sessions.

- Financial allocation/locking tests използват concurrent transactions, не mocked repositories.

- Worker claim тестовете използват FOR UPDATE SKIP LOCKED върху два worker connections.

## **5.2 Transaction boundary tests**

| **Scenario**                           | **Expected**                                                                                    |
|----------------------------------------|-------------------------------------------------------------------------------------------------|
| Domain command fails before commit     | No partial business mutation, no audit/outbox residue except explicit failed-command telemetry. |
| Domain mutation + audit + outbox       | Commit together atomically.                                                                     |
| File generation fails after DB intent  | Job FAILED/retry; no finalized GeneratedDocument referencing missing file.                      |
| Payment allocation concurrent requests | At most valid total is committed; loser gets stable conflict response.                          |
| Scheduler duplicate tick               | Only one deterministic schedule fire/job is created.                                            |

# **6. Migration test plan**

07 изисква Django migrations и expand/contract discipline. Migration testing е mandatory release gate, защото schema corruption е по-скъп дефект от application bug.

| **Gate**                  | **Как се изпълнява**                                                                           |
|---------------------------|------------------------------------------------------------------------------------------------|
| Fresh install             | Empty PostgreSQL → `manage.py migrate` → schema smoke tests.                                  |
| Upgrade path              | Snapshot/schema от предишната release → upgrade head → data invariants.                        |
| Downgrade where supported | Upgrade then downgrade selected reversible migrations in CI/dev only.                          |
| Expand/contract           | Old code + expanded schema compatibility where migration plan го изисква.                      |
| Large-table safety        | Review locks/table rewrite risk; migration script must not assume tiny production tables.      |
| Backup/recovery rehearsal | За destructive/high-risk migration staging run has documented restore point and recovery step. |

## **6.1 Migration quality gate**

- Autogenerate diff се review-ва; не се merge-ва blindly.

- Няма implicit column type/data loss без explicit data migration и recovery plan.

- Индекс/constraint naming е deterministic.

- Нов NOT NULL върху populated table използва safe staged pattern, когато е необходимо.

- Production migration има estimated risk class: LOW / MEDIUM / HIGH.

# **7. API contract tests**

## **7.1 OpenAPI contract**

- OpenAPI JSON се генерира в CI и се diff-ва спрямо committed API contract artifact.

- Breaking change в /api/v1 не се merge-ва без versioning decision.

- operationId е unique и stable за generated TypeScript client.

- Request/response DTOs не изкарват DB-internal fields или sensitive plaintext.

## **7.2 Endpoint behavior**

| **Class**      | **Mandatory assertions**                                                          |
|----------------|-----------------------------------------------------------------------------------|
| Authentication | Unauthenticated→401; expired/revoked session→401.                                 |
| Authorization  | Wrong role/company scope→403/404 according to leakage policy.                     |
| Validation     | Malformed/invalid DTO→422 with stable error contract.                             |
| Conflict       | Version/idempotency/business conflict→409 with stable error_code.                 |
| Idempotency    | Same key + same request returns same logical result; incompatible reuse rejected. |
| Audit          | Business-significant command produces expected AuditEvent.                        |
| Async          | Long operation returns 202 + job reference; final state polled through jobs API.  |

# **8. Process B — Trainer critical-path tests**

03 acceptance tests се превръщат в автоматизирани suites. Следните journeys са release-critical.

1\. Create Trainer → create TrainerAssignment → generate/finalize contract → activate assignment.

2\. Capture InsuranceDeclaration/MonthStatus → validate all required months.

3\. Complete → Accept → Calculate → Accountant approve calculation.

4\. Generate required payment/compliance artifacts → record TrainerPayout → reconcile bank transaction.

5\. Prepare D1/D6/tax/compliance batch according to pinned LegalRuleSet; annual inclusion in art.73 preparation.

6\. Attempt illegal skips (e.g. PAID before calculation/approval) and verify hard rejection.

7\. Revise calculation/document via versioned replacement; old finalized evidence remains immutable.

## **8.1 Financial assertions**

- Gross, expenses, bases, contributions, withheld tax and net amount reconcile exactly to line totals.

- Rule-set version and input snapshot are persisted and replayable.

- Trainer payout amount cannot silently exceed approved payable amount.

- No compliance batch contains records from a different company scope.

# **9. Process A — Participant/revenue critical-path tests**

1\. Create Participant/Payer → Enrollment → price/discount → PaymentPlan with 1 or N Installments.

2\. Import bank statement → exact reference suggestion → human confirm allocation → balance becomes correct.

3\. One bank transaction split across multiple installments; one installment funded by multiple transactions.

4\. Partial payment, overpayment/credit and later allocation behavior.

5\. Duplicate bank file and duplicate transaction do not duplicate revenue.

6\. Reverse allocation → balances/read model revert correctly while audit history stays.

7\. Cancellation/refund path creates correct financial state without deleting original payment facts.

8\. SalesDocument generated only when applicable by current rule/configuration; no duplicate document per logical event.

# **10. Process C — reporting/export tests**

1\. Build reporting period snapshot from Process A/B facts; control totals match source queries.

2\. Run reconciliation and produce issues for intentional fixture mismatches.

3\. Generate accounting export with deterministic row order/format/checksum.

4\. Re-run same export idempotently; historical run remains reproducible from its snapshot/profile version.

5\. Lock period then reject unauthorized mutation that would invalidate locked reporting without correction workflow.

6\. Annual art.73 preparation aggregates only eligible trainer payments for selected company/year.

# **11. Bank import & reconciliation tests**

| **Area**              | **Mandatory cases**                                                                                         |
|-----------------------|-------------------------------------------------------------------------------------------------------------|
| Parser adapters       | CSV/XLSX normal; encoding; separator; date format; decimal comma; missing required columns; corrupted file. |
| Fingerprint           | Same transaction imported twice; same file twice; legitimate similar transactions remain distinct.          |
| Matching              | Exact enrollment/reference; payer/IBAN hint; amount/date hint; ambiguous candidates remain suggestions.     |
| Human confirmation    | No v0.1 suggestion creates allocation without explicit confirm command.                                     |
| Allocation            | Partial/split/multi-enrollment; max allocatable; currency mismatch rejection.                               |
| Reversal              | Immutable original allocation + reversal record; derived balance returns correctly.                         |
| Trainer payout/refund | Reconciliation links do not mix CREDIT/DEBIT direction or wrong entity type.                                |

# **12. Background jobs & scheduler tests**

1\. Two workers race for same jobs: each row claimed once per lease using SKIP LOCKED.

2\. Worker crashes after claim: stale heartbeat recovery returns eligible job to queue or fails by policy.

3\. Handler crashes after external/file effect but before final DB update: retry remains idempotent.

4\. Transient error retries with backoff; permanent/domain error fails without retry loop.

5\. Max attempts produces FAILED and preserves stable error_code.

6\. Same schedule tick on two scheduler instances produces one deterministic job due to leader/advisory lock + fire key.

7\. Misfire policy behaves as configured after downtime; no burst duplication.

8\. Cooperative cancel prevents new effects and ends in CANCELLED when supported.

9\. Outbox event and domain mutation commit atomically; dispatcher can safely replay pending events.

# **13. Documents & template tests**

## **13.1 Structural tests**

- Every active template compiles/renders with minimal and maximal representative context.

- Missing required placeholder fails before finalization with stable error.

- Template version pinning: old GeneratedDocument remains tied to old template version.

- Generated file checksum matches StoredFile metadata; missing blob/file is detected.

- Finalized document is immutable; replacement creates a new version/evidence record.

## **13.2 Visual regression**

Critical DOCX/PDF templates имат render fixtures. CI може да прави structural checks автоматично; визуалните layout changes се review-ват на staging/release candidate. За договор, приемо-предавателен протокол и ключови финансови документи се пази golden render baseline по template version.

| **Check**         | **Acceptance**                                              |
|-------------------|-------------------------------------------------------------|
| PDF/DOCX opens    | No corruption; expected page count range.                   |
| No missing glyphs | Bulgarian text and currency render correctly.               |
| Tables            | No clipping/overlap; headers repeat where applicable.       |
| Sensitive output  | Only fields required by the specific document are present.  |
| Filename/storage  | Deterministic safe filename and company-scoped storage key. |

# **14. Frontend / UI tests**

## **14.1 Component tests**

- Forms: required fields, validation messages, disabled/allowed actions based on read model.

- Tables: filters, pagination, empty/loading/error states.

- Sensitive fields: masked by default; reveal action permission-controlled and audited where specified.

- Concurrency: stale version conflict shows refresh/retry UX, not silent overwrite.

- Async jobs: 202 response displays progress/status and handles FAILED/CANCELLED states.

## **14.2 E2E browser tests**

E2E suite покрива само high-value journeys, а не всяка UI комбинация. Тестовете използват stable data-testid/accessibility roles, не brittle CSS selectors.

| **Journey**                                                | **Role**                               |
|------------------------------------------------------------|----------------------------------------|
| Login → Course create → Trainer create → Assignment create | ADMIN                                  |
| Assignment calculation review/approve                      | ACCOUNTANT                             |
| Participant enrollment → payment plan → bank allocation    | ADMIN/ACCOUNTANT per permission matrix |
| Reporting period → reconciliation → export                 | ACCOUNTANT                             |
| Document generation job → download finalized result        | Authorized role                        |
| Forbidden action hidden + API also rejects direct call     | Restricted role                        |

# **15. Security & privacy tests**

| **Control**          | **Automated/manual gate**                                                                           |
|----------------------|-----------------------------------------------------------------------------------------------------|
| Auth/session         | Session fixation/expiry/revocation; secure cookie flags; CSRF protection where cookie auth applies. |
| RBAC/company scope   | Matrix tests for every command family; cross-company ID probing.                                    |
| PII redaction        | Logs/errors/jobs never contain raw EGN/LNCh/full IBAN/secrets.                                      |
| Encryption           | Sensitive columns are not plaintext at rest; fingerprint/search field separate.                     |
| Secrets              | Secret scan in repository/image; no secret committed in fixtures.                                   |
| Files                | Unauthorized download denied; path traversal/content-type/size validations.                         |
| Dependency/container | Dependency vulnerability scan and image scan gate at configured severity.                           |
| Headers/TLS          | Staging/prod security headers and HTTPS/VPN exposure verified.                                      |
| Audit tampering      | Application roles cannot update/delete audit history through normal API.                            |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>PII test invariant<br />
</strong>Test failure output, CI artifacts и screenshots не трябва да публикуват synthetic или real secrets in clear beyond what is explicitly safe. Production data е забранена в CI.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **16. Performance & capacity tests**

Приложението е вътрешна система и не се оптимизира за internet-scale. Performance тестовете са pragmatic: предотвратяват N+1, неограничени exports и blocking operations.

| **Scenario**             | **Baseline acceptance v0.1**                                                                   |
|--------------------------|------------------------------------------------------------------------------------------------|
| List endpoints           | Typical first page p95 \< 500 ms в staging-like environment при representative fixture volume. |
| Simple command           | p95 \< 750 ms excluding async work.                                                            |
| Long work                | Returns 202 quickly; heavy render/import/export runs in worker.                                |
| Pagination               | No unbounded list endpoints; server-enforced maximum page size.                                |
| Bank import              | Representative statement processed without request timeout; progress visible via job.          |
| Concurrent worker claims | No duplicate claimed job; throughput scales with worker count for independent jobs.            |
| DB query plan            | Critical list/reconciliation queries reviewed for index usage with representative data.        |

Конкретни hardware-dependent thresholds се калибрират след staging deployment. Те не трябва да се hard-code-ват като бизнес SLA без measurement.

# **17. Coverage policy**

Coverage е сигнал, не доказателство за качество. Минимумите предотвратяват нетестирани участъци, но не заменят scenario coverage.

| **Area**                         | **Minimum gate**      | **Допълнително изискване**                             |
|----------------------------------|-----------------------|--------------------------------------------------------|
| Calculation/legal rules          | 95% branch            | 100% of approved golden fixtures pass.                 |
| Bank parsers/matching pure logic | 90% branch            | Every supported adapter has malformed/duplicate cases. |
| Domain/state machines            | 90% branch            | Every transition and rejection path tested.            |
| Backend overall                  | 80% line              | No critical module excluded from coverage.             |
| Frontend application code        | 75% line              | Critical screens covered by E2E/component tests.       |
| Migrations/config/scripts        | Not percentage-driven | Scenario/upgrade tests mandatory instead.              |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Coverage exception<br />
</strong>Temporary exclusion requires code comment/config rationale + issue. Generated client code and generated migration boilerplate may be excluded, but custom migration/data logic may not.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **18. CI quality gates**

<img src="assets/15/media/image2.png" style="width:6.8in;height:0.48815in" />

*Фигура 2. Pull-request pipeline. Всеки блок е blocking gate за merge.*

| **Gate**             | **Blocking conditions**                                                  |
|----------------------|--------------------------------------------------------------------------|
| Formatting/lint      | Ruff/formatter/backend lint; ESLint/frontend formatting; no violations.  |
| Type safety          | mypy/pyright baseline as configured; TypeScript strict build; no errors. |
| Secrets/dependencies | No committed secret; dependency/container severity policy passes.        |
| Unit tests           | All pass; coverage thresholds pass.                                      |
| Integration tests    | Real PostgreSQL; transactions/constraints/concurrency pass.              |
| Migration tests      | Fresh install + upgrade path pass.                                       |
| API contract         | OpenAPI generated diff reviewed; generated client compiles.              |
| Build                | Backend/frontend/container builds reproducibly.                          |
| E2E smoke            | Critical PR subset passes on ephemeral/staging-like environment.         |

## **18.1 Flaky-test policy**

- Flaky failure се третира като defect, не като „rerun until green“.

- Автоматичен one-time diagnostic rerun може да се използва за доказване на flakiness, но original failure се запазва.

- Quarantine е допустима само за non-critical test с issue, owner, дата и краен срок; critical financial/security tests не се quarantinе-ват.

- CI събира logs/artifacts достатъчни за diagnosis без PII leakage.

# **19. Release gates**

<img src="assets/15/media/image3.png" style="width:6.8in;height:0.5157in" />

*Фигура 3. Release candidate преминава staging, migration rehearsal, smoke/security и human approval преди production.*

| **Gate**               | **Required evidence**                                                                 |
|------------------------|---------------------------------------------------------------------------------------|
| RC build               | Immutable image/artifact versions and changelog.                                      |
| Staging deploy         | Same deployment mechanism as production; config validation.                           |
| Migration rehearsal    | Backup/restore point + upgrade result + migration risk classification.                |
| Functional             | Full critical E2E suite and domain regression green.                                  |
| Security               | Mandatory scans/tests green; no unresolved critical/high issue according to policy.   |
| Documents/calculations | Relevant golden fixtures/render checks green when changed.                            |
| Human approval         | Release checklist signed/recorded by authorized maintainer.                           |
| Post-deploy            | Health checks, login, read-only critical smoke, job worker/scheduler health verified. |

# **20. Defect severity и release policy**

| **Severity** | **Пример**                                                                                                       | **Release rule**                                   |
|--------------|------------------------------------------------------------------------------------------------------------------|----------------------------------------------------|
| S0 Critical  | Data loss/corruption, cross-company/PII exposure, incorrect money/compliance that can be submitted, auth bypass. | Stop release / incident response.                  |
| S1 High      | Wrong workflow transition, duplicate payment allocation, broken migration, unrecoverable job loop.               | No release until fixed or explicitly rolled back.  |
| S2 Medium    | Non-critical function wrong with workaround; report/filter defect.                                               | Can release only with owner + documented decision. |
| S3 Low       | Cosmetic/wording/minor UX issue.                                                                                 | May defer; tracked in backlog.                     |

# **21. Traceability matrix**

Всеки implementation feature трябва да може да се проследи от specification requirement до automated/manual test. Не въвеждаме тежка ALM система; достатъчен е стабилен naming convention в test IDs/markers и PR checklist.

| **Spec**            | **Test marker/suite**      | **Пример**                                 |
|---------------------|----------------------------|--------------------------------------------|
| 03 Process B        | process_b / trainer        | test_assignment_cannot_pay_before_approval |
| 04 Process A        | process_a / revenue        | test_split_payment_updates_installments    |
| 05 Process C        | process_c / reporting      | test_export_control_totals_match_snapshot  |
| 06 Shared contracts | api_contract / idempotency | test_idempotency_key_replay                |
| 07 DB               | db / migration             | test_upgrade_previous_release_to_head      |
| 09 Security         | security                   | test_cross_company_access_denied           |
| 10 Documents        | documents                  | test_finalized_document_immutable          |
| 11 Legal Rules      | calculation / golden       | test_ruleset_2026_boundary_fixture         |
| 13 Bank             | bank                       | test_duplicate_transaction_fingerprint     |
| 14 Jobs             | jobs / scheduler           | test_two_workers_claim_distinct_jobs       |

# **22. Test repository structure**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>backend/tests/ (cross-app; app-specific tests live in &lt;app&gt;/tests/)<br />
unit/<br />
domain/<br />
calculations/<br />
parsers/<br />
integration/<br />
api/<br />
services/<br />
migrations/<br />
concurrency/<br />
jobs/<br />
contract/<br />
openapi/<br />
documents/<br />
fixtures/<br />
legal_rules/<br />
bank_files/<br />
templates/<br />
<br />
frontend/<br />
src/**/*.test.tsx<br />
e2e/<br />
process_a/<br />
process_b/<br />
process_c/<br />
security/<br />
<br />
tests/<br />
release/<br />
restore/<br />
performance/</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **22.1 Naming**

- Имената описват observable behavior, не implementation detail.

- AAA/Given-When-Then structure е препоръчителна за business tests.

- Test IDs могат да носят marker/spec reference, но не трябва да зависят от page number на DOCX.

- Golden fixture filenames включват rule/template/profile version.

# **23. Test doubles policy**

| **Dependency**    | **Default in unit tests**                           | **Default in integration/E2E**                |
|-------------------|-----------------------------------------------------|-----------------------------------------------|
| PostgreSQL        | Repository fake allowed only for pure domain tests. | Real PostgreSQL required.                     |
| Clock             | Injected/frozen clock.                              | Controlled test clock where possible.         |
| File storage      | Temp local adapter.                                 | Same storage interface; staging-like backing. |
| DOCX/PDF renderer | Stub only for narrow service unit test.             | Real renderer for contract/render tests.      |
| External bank     | No direct API in v0.1; parser fixtures.             | Real exported fixture files.                  |
| Email/SMS         | Out of scope.                                       | Out of scope.                                 |
| Worker/scheduler  | Direct handler call for unit.                       | Real DB queue + worker loop for integration.  |

# **24. Failure-injection и resilience tests**

1\. Kill worker after file render but before success commit; retry must not duplicate finalized document.

2\. Kill worker while job lease active; stale recovery must make job eligible by policy.

3\. Interrupt bank import after normalized rows but before batch completion; rerun must remain duplicate-safe.

4\. DB deadlock/serialization conflict simulation on financial allocation; command retries or returns stable conflict without partial data.

5\. Object/file storage unavailable: job fails/retries with no dangling finalized metadata.

6\. Scheduler downtime crossing multiple due runs: configured misfire policy is honored.

7\. OpenAPI/client mismatch deliberately introduced in CI fixture: contract gate must fail.

8\. High-risk migration rehearsal on staging backup: restore procedure returns service to known good state.

# **25. Test reporting и artifacts**

- CI публикува JUnit-compatible test results, coverage reports и failed-test logs.

- Failed E2E може да публикува screenshot/video само ако няма sensitive data; fixtures са synthetic.

- Migration jobs пазят schema/version logs и SQL error context.

- Document render tests пазят diff/preview artifacts за review само при промяна/failure.

- Performance suite пази comparison baseline по release, а не абсолютни vanity metrics.

- Quality gate decision се вижда ясно на PR/release, без нужда от ръчно събиране на резултати.

# **26. Definition of Done за feature**

| **\#** | **Критерий**                                                                               |
|--------|--------------------------------------------------------------------------------------------|
| 1      | Requirement/behavior е свързан с 02–14 specification и няма неописана бизнес логика.       |
| 2      | Happy path + relevant negative/boundary tests са добавени.                                 |
| 3      | Permission/company-scope tests са добавени за нов command/read endpoint.                   |
| 4      | Audit/idempotency/concurrency behavior е тестван, когато функцията е business-significant. |
| 5      | DB migration има fresh-install/upgrade test, ако schema се променя.                        |
| 6      | OpenAPI client е regenerated и frontend compiles, ако API contract се променя.             |
| 7      | Sensitive data не се появява в logs/errors/test artifacts.                                 |
| 8      | All mandatory CI gates pass.                                                               |
| 9      | Documentation/spec amendment е направено, ако implementation променя contract.             |
| 10     | Feature може да бъде demonstrated on staging with synthetic data.                          |

# **27. Implementation order за test infrastructure**

1\. Създай pytest + pytest-django/Vitest/Playwright foundations и deterministic fixture factories.

2\. CI: lint/typecheck/secret scan + unit test jobs.

3\. PostgreSQL test container/service + Django migrations fresh-install fixture.

4\. Backend integration test harness със session rollback/schema isolation strategy.

5\. OpenAPI artifact generation + contract diff + TypeScript client build.

6\. Coverage collection/gates и per-module markers.

7\. Critical Course/Trainer/TrainerAssignment vertical-slice tests.

8\. Calculation golden-fixture harness.

9\. Bank parser/fingerprint/allocation fixtures.

10\. Background worker/scheduler concurrency/failure harness.

11\. Document render/contract test harness.

12\. Playwright E2E on staging-like Docker stack.

13\. Security scans, dependency/image scans и release checklist automation.

14\. Migration upgrade/restore rehearsal job for release candidates.

15\. Performance baseline suite for representative data volumes.

# **28. Първи executable quality milestone**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Milestone Q1<br />
</strong>Преди да се имплементира сложна бизнес логика, repository трябва да има green CI за: Dockerized PostgreSQL → manage.py migrate → Django health + Course CRUD integration test → OpenAPI generation → Next.js typecheck/build → един Playwright login/Course-create smoke. Това валидира целия delivery path от DB до UI.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

След Q1 всеки следващ vertical slice добавя tests на същите слоеве. Така качеството не се „добавя накрая“, а расте заедно с продукта.
