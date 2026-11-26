**05 — PROCESS C**

**Фирмени отчети и счетоводни експорти**

Програмистка спецификация • v0.1

| **Параметър**       | **Стойност**                                                                                           |
|---------------------|--------------------------------------------------------------------------------------------------------|
| Версия              | 0.1                                                                                                    |
| Статус              | Baseline за имплементация на Process C                                                                 |
| Дата                | 23.09.2026                                                                                             |
| Родителски документ | 01 — Архитектура и концепция v0.1                                                                      |
| Domain model        | 02 — DOMAIN MODEL v0.1                                                                                 |
| Входни процеси      | 03 — Process B; 04 — Process A                                                                         |
| Основна цел         | Агрегиране, контрол, snapshot отчети и счетоводни export packages без изграждане на пълно счетоводство |
| Ключов принцип      | Process C не създава нови финансови факти; той чете и пакетира факти от A/B/BankTransaction            |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Ключова цел<br />
</strong>Системата да даде на управителя и счетоводителя една проверима картина на получените плащания, дължимите/изплатени хонорари, банковите движения и compliance статусите, а после да произведе повторяем счетоводен export с проследим произход до всеки източников запис.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, граници и дефиниция на Process C**

Process C е read-and-export слой над оперативните процеси. Той НЕ е счетоводна система, не води главна книга и не определя самостоятелно счетоводни статии. Неговата задача е да агрегира валидирани факти от Process A, Process B и банковите транзакции, да създава контролни справки и да генерира стандартизирани export packages за счетоводител или външен счетоводен софтуер.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Критично разграничение<br />
</strong>„Получено по банка“ не е автоматично равно на „счетоводен приход“, а „изчислен хонорар“ не е автоматично равно на „счетоводен разход за периода“. Process C показва точните бизнес факти и техните дати; счетоводното признаване остава в счетоводния процес/софтуер.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **1.1 В обхвата**

- Оперативни фирмени справки по период, курс и контрагент.

- Агрегиране на банково получени плащания от курсисти/платци.

- Агрегиране на договорени, изчислени и изплатени суми към обучители.

- Обобщение на employer contributions, withheld tax и compliance статуси, без повторно изчисляване на Process B.

- Контролна bank reconciliation справка между известни бизнес събития и BankTransaction.

- ReportingPeriod snapshot с versioning и lock за повторяемост.

- Счетоводни export packages по конфигурируем профил.

- Годишен operational pack за счетоводителя/управителя.

- Audit trail за създаване, валидиране, генериране и предаване на export.

- API за четене на фирмени отчети и генериране на export файлове.

## **1.2 Извън обхвата**

- Сметкоплан и двойно счетоводно записване.

- Автоматично определяне на дебит/кредит без изрично конфигуриран accounting mapping profile.

- Амортизации, склад, активи, запаси, каса и други несвързани счетоводни подсистеми.

- Годишно данъчно преобразуване, корпоративен данък и официално приключване на счетоводството.

- Автоматично подаване на фирмени декларации към институции без отделна одобрена интеграция.

- Редактиране на източникови плащания, договори, калкулации или compliance данни от екрана на Process C.

## **1.3 Непроменими архитектурни принципи**

| **ID**   | **Принцип**                         | **Изискване**                                                                                              |
|----------|-------------------------------------|------------------------------------------------------------------------------------------------------------|
| C-INV-01 | Read, do not invent                 | Всеки ред в отчет/export трябва да се проследява до source entity/event от A/B/BankTransaction.            |
| C-INV-02 | No hidden recalculation             | Process C не преизчислява данък/осигуровки; използва approved FeeCalculation/Compliance data.              |
| C-INV-03 | Snapshot reproducibility            | Заключен ReportingPeriod пази data_cutoff и revision; един и същ snapshot трябва да даде същите резултати. |
| C-INV-04 | Operational != statutory accounting | UI използва точни термини: received cash, outstanding, approved fee, paid payout и др.                     |
| C-INV-05 | Export traceability                 | Всеки export файл съдържа run ID/version и може да се възпроизведе от snapshot + profile version.          |
| C-INV-06 | No destructive overwrite            | Корекция след заключен период/генериран export създава нов revision/superseding export.                    |
| C-INV-07 | Currency explicit                   | Всяка парична стойност се отчита с currency; агрегиране между валути е забранено без изрично FX правило.   |
| C-INV-08 | Human approval                      | Financial/annual export се счита за финален само след одобрение от роля с право ACCOUNTING_APPROVE.        |

# **2. Данни и зависимости**

<img src="assets/05/media/image1.png" style="width:6.6in;height:1.94457in" />

## **2.1 Източници на факти**

| **Източник** | **Примери за използвани факти**                                                                                    | **Process C може ли да редактира?**          |
|--------------|--------------------------------------------------------------------------------------------------------------------|----------------------------------------------|
| Process A    | Enrollment, agreed_price, installments, allocations, refunds, sales documents, incoming BankTransaction            | Не                                           |
| Process B    | TrainerAssignment, approved FeeCalculation, TrainerPayout, ComplianceBatch/Record, annual trainer reporting status | Не                                           |
| Shared Bank  | Incoming/outgoing BankTransaction, account/date/amount/reference, reconciliation linkage                           | Не; само показва issues                      |
| Core         | Company, Course, User/Role, LegalRuleSet metadata                                                                  | Не, освен reporting settings с отделно право |

## **2.2 Reporting facts — read model, не нова истина**

За performance и стабилни exports може да има материализиран read model (views/materialized views или snapshot rows), но той не става system of record. Всяка reporting fact row трябва да носи source_type, source_id, event_date, amount, currency и source_updated_at/version.

| **Факт**                 | **Дата**                                    | **Сума**               | **Source**                               |
|--------------------------|---------------------------------------------|------------------------|------------------------------------------|
| PARTICIPANT_BANK_RECEIPT | bank booking/value date                     | BankTransaction.amount | BankTransaction + Allocation             |
| ENROLLMENT_RECEIVABLE    | snapshot as_of_date                         | outstanding derived    | Enrollment + Installments + Allocations  |
| TRAINER_FEE_APPROVED     | FeeCalculation.approved_at/effective period | gross/net/components   | FeeCalculation                           |
| TRAINER_PAYOUT           | BankTransaction/Payout date                 | net payout             | TrainerPayout + outgoing BankTransaction |
| EMPLOYER_CONTRIBUTION    | approved calculation/compliance period      | amount                 | FeeCalculation/ComplianceRecord          |
| WITHHELD_TAX             | approved calculation/compliance period      | amount                 | FeeCalculation/ComplianceRecord          |
| REFUND_PAID              | outgoing bank date                          | Refund.amount          | Refund + BankTransaction                 |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Data ownership<br />
</strong>Ако отчет покаже грешна сума, корекцията се прави в source process (A или B), после се обновява snapshot/export. Process C няма „edit amount“ за финансови факти.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Нови domain entities за Process C**

Тези entities са допълнение към 02 — DOMAIN MODEL и следва да бъдат върнати в Domain Model v0.2 преди production migrations.

## **3.1 ReportingPeriod**

| **Поле**             | **Тип**               | **Правило**                                    |
|----------------------|-----------------------|------------------------------------------------|
| id                   | UUID                  | PK                                             |
| company_id           | UUID FK               | Required                                       |
| period_type          | enum                  | MONTH / QUARTER / YEAR / CUSTOM                |
| start_date           | date                  | Inclusive                                      |
| end_date             | date                  | Inclusive; \>= start_date                      |
| status               | enum                  | OPEN / REVIEW / LOCKED / SUPERSEDED            |
| revision             | integer               | \>=1; unique per company+period range+revision |
| data_cutoff_at       | timestamptz nullable  | Set when entering REVIEW/LOCKED                |
| locked_at/by         | timestamp+FK nullable | Required for LOCKED                            |
| supersedes_period_id | UUID FK nullable      | При нова revision след корекция                |
| notes                | text nullable         | Internal                                       |

## **3.2 AccountingExportProfile**

| **Поле**         | **Тип**     | **Правило**                                                                      |
|------------------|-------------|----------------------------------------------------------------------------------|
| id               | UUID        | PK                                                                               |
| company_id       | UUID FK     | Required                                                                         |
| code             | varchar     | Unique per company                                                               |
| name             | varchar     | Human label                                                                      |
| format           | enum        | CSV / XLSX / JSON / ZIP_PACKAGE                                                  |
| schema_version   | varchar     | Versioned contract                                                               |
| mapping_json     | jsonb       | Column mapping, date format, decimal separator, optional account codes           |
| include_sections | jsonb/array | Receipts / refunds / trainer fees / payouts / contributions / taxes / sales docs |
| is_active        | boolean     | Default true                                                                     |
| created_at       | timestamptz | Immutable creation metadata                                                      |

## **3.3 AccountingExportRun**

| **Поле**                 | **Тип**               | **Правило**                                                        |
|--------------------------|-----------------------|--------------------------------------------------------------------|
| id                       | UUID                  | PK                                                                 |
| company_id               | UUID FK               | Required                                                           |
| reporting_period_id      | UUID FK               | Required for final export                                          |
| profile_id               | UUID FK               | Required                                                           |
| profile_version_snapshot | jsonb                 | Immutable snapshot of mapping/profile                              |
| status                   | enum                  | DRAFT / VALIDATED / GENERATED / DELIVERED / CANCELLED / SUPERSEDED |
| idempotency_key          | varchar               | Unique for generate command                                        |
| row_count                | integer               | Set after generate                                                 |
| total_summary_json       | jsonb                 | Control totals by section/currency                                 |
| generated_document_id    | UUID FK nullable      | File/package                                                       |
| generated_at/by          | timestamp+FK nullable | Audit                                                              |
| delivered_at/by          | timestamp+FK nullable | Manual confirmation                                                |
| supersedes_run_id        | UUID FK nullable      | Replacement export                                                 |

## **3.4 AccountingExportLine (optional persisted projection)**

MVP може да генерира lines streaming от snapshot, но за максимална auditability препоръчваме финалният GENERATED run да пази canonical export lines или hash manifest. Това позволява byte-for-byte verification без повторно query-ване на mutable operational tables.

| **Поле**      | **Тип**       | **Правило**                                                                   |
|---------------|---------------|-------------------------------------------------------------------------------|
| id            | UUID          | PK                                                                            |
| export_run_id | UUID FK       | Required                                                                      |
| sequence_no   | integer       | Stable ordering                                                               |
| section       | enum          | RECEIPT / REFUND / TRAINER_FEE / PAYOUT / CONTRIBUTION / TAX / SALES_DOCUMENT |
| source_type   | varchar       | Entity/event type                                                             |
| source_id     | UUID/text     | Trace to source                                                               |
| event_date    | date          | Export date dimension                                                         |
| amount        | numeric(18,2) | Signed semantics defined by section                                           |
| currency      | char(3)       | Required                                                                      |
| payload_json  | jsonb         | Canonical mapped row before file serialization                                |
| source_hash   | varchar       | Detect source drift                                                           |

## **3.5 ReconciliationIssue**

| **Поле**        | **Тип**               | **Правило**                                                                                                                        |
|-----------------|-----------------------|------------------------------------------------------------------------------------------------------------------------------------|
| id              | UUID                  | PK                                                                                                                                 |
| company_id      | UUID FK               | Required                                                                                                                           |
| period_id       | UUID FK nullable      | Optional period                                                                                                                    |
| issue_type      | enum                  | UNALLOCATED_BANK_TX / PAYOUT_NOT_RECONCILED / REFUND_NOT_RECONCILED / SOURCE_CHANGED_AFTER_CUTOFF / CONTROL_TOTAL_MISMATCH / OTHER |
| source_type/id  | varchar + id          | Affected source                                                                                                                    |
| severity        | enum                  | INFO / WARNING / BLOCKING                                                                                                          |
| status          | enum                  | OPEN / ACKNOWLEDGED / RESOLVED / WAIVED                                                                                            |
| resolution_note | text nullable         | Required for WAIVED                                                                                                                |
| resolved_at/by  | timestamp+FK nullable | Audit                                                                                                                              |

# **4. ReportingPeriod workflow**

<img src="assets/05/media/image2.png" style="width:6.5in;height:0.67563in" />

## **4.1 Състояния и преходи**

| **От** | **Команда**     | **Предусловия**                                                     | **До**                         |
|--------|-----------------|---------------------------------------------------------------------|--------------------------------|
| OPEN   | prepare_review  | Има валиден date range; няма друг active revision за същия range    | REVIEW                         |
| REVIEW | lock_period     | Няма BLOCKING issues; control totals изчислени; ACCOUNTANT approval | LOCKED                         |
| REVIEW | reopen          | Reason required; няма final delivered export                        | OPEN                           |
| LOCKED | create_revision | Reason required; source correction exists                           | SUPERSEDED + new OPEN revision |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Lock не е счетоводно приключване<br />
</strong>LOCKED означава само: „този snapshot е одобрен за отчет/export в нашата система“. Не означава правно или счетоводно приключване на периода.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **4.2 Prepare review**

1\. Системата записва data_cutoff_at = current timestamp.

2\. Изчислява read-model snapshot/control totals за периода.

3\. Сканира за reconciliation issues и source data anomalies.

4\. Генерира checklist: банкови транзакции, allocations, payouts, refunds, trainer calculations, compliance statuses.

5\. Преминава към REVIEW само ако snapshot build е успешен; WARNING issues са допустими, BLOCKING issues не пречат на REVIEW, но блокират LOCKED.

## **4.3 Lock period**

1\. Изисква ACCOUNTING_APPROVE permission.

2\. Всички BLOCKING issues трябва да са RESOLVED или WAIVED с reason и approver.

3\. Записват се final control totals и source watermark/version set.

4\. Period becomes immutable; няма in-place unlock.

5\. Всяка по-късна корекция се реализира с create_revision и supersedes_period_id.

# **5. Основни фирмени справки**

Справките са оперативни и трябва ясно да обозначават дали показват cash, receivable, approved expense component или compliance status. Не използваме счетоводни термини, ако нямаме съответното счетоводно правило.

## **5.1 Company overview dashboard**

| **KPI**                     | **Дефиниция**                                                                | **Drill-down**                  |
|-----------------------------|------------------------------------------------------------------------------|---------------------------------|
| Received bank payments      | Сума на reconciled incoming BankTransaction за избрания период, по currency. | Transactions → Enrollment       |
| Enrollment outstanding      | Outstanding по active/eligible enrollments към as_of_date.                   | Installments → Enrollment       |
| Overdue enrollment amount   | Outstanding installments с due_date \< as_of_date.                           | Overdue list                    |
| Approved trainer gross fees | Approved FeeCalculation.gross_amount с избран period/effective-date rule.    | TrainerAssignment → Calculation |
| Trainer net payouts paid    | Reconciled TrainerPayout outgoing bank transactions.                         | Payout → BankTransaction        |
| Employer contributions      | Approved employer contribution components from Process B.                    | Calculation/Compliance          |
| Withheld tax                | Approved withholding components from Process B.                              | Calculation/Compliance          |
| Unallocated bank amount     | Bank transactions/credits without complete business allocation.              | Reconciliation issues           |

## **5.2 Course profitability — operational view**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не е счетоводна печалба<br />
</strong>Тази справка показва operational margin: договорени/получени суми от записванията минус определени training-related costs. Тя не включва всички фирмени разходи и не се представя като счетоводна печалба.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Колона**                   | **Източник**                                                                  |
|------------------------------|-------------------------------------------------------------------------------|
| Course                       | Course                                                                        |
| Agreed enrollment value      | Enrollment.agreed_price snapshots                                             |
| Received cash                | Incoming reconciled bank transactions allocated to enrollments                |
| Outstanding                  | Derived enrollment outstanding                                                |
| Trainer gross fee            | Approved FeeCalculation.gross_amount                                          |
| Employer contributions       | Approved calculation components                                               |
| Refunds paid                 | Refund + outgoing bank transaction                                            |
| Operational margin cash view | Received cash - paid/refunded trainer-related cash components; label explicit |

## **5.3 Reconciliation report**

- Incoming bank transactions without Enrollment/CREDIT allocation.

- Outgoing trainer payout marked PAID without matching outgoing BankTransaction.

- Approved Refund without reconciled outgoing BankTransaction.

- Duplicate/suspected duplicate bank import fingerprints.

- Allocation/control totals that do not equal source transaction available amount.

- Source records changed after ReportingPeriod.data_cutoff_at.

- Generated export whose canonical source hashes no longer match current source records.

## **5.4 Annual operational pack**

Annual pack е ZIP/PDF/XLSX пакет за счетоводителя/управителя. Той не замества официални декларации. В baseline включва контролни отчети и source listings, така че счетоводителят да може да сравни системата с счетоводния софтуер.

- Annual participant receipts/refunds listing by currency.

- Annual trainer approved fees and payouts listing.

- Employer contributions/withheld tax summary from Process B.

- Compliance status matrix (подадено/прието/неприложимо/issue) без повторно подаване.

- Course operational summary.

- Bank reconciliation exceptions.

- Export manifest с версии и hashes.

# **6. Accounting export engine**

<img src="assets/05/media/image3.png" style="width:6.5in;height:1.92805in" />

## **6.1 Export contract**

ExportProfile е versioned mapping contract между нашата система и конкретен счетоводен процес/софтуер. Никоя промяна на колоните или semantics не трябва да изменя вече генерирани run-ове.

| **Правило**              | **Изискване**                                                                                             |
|--------------------------|-----------------------------------------------------------------------------------------------------------|
| Stable schema            | schema_version присъства в metadata/manifest.                                                             |
| Source trace             | Всеки row носи source_type/source_id или stable business reference.                                       |
| Dates explicit           | Минимум event_date; при нужда booking_date/effective_period отделно.                                      |
| Amounts explicit         | amount + currency; decimal без locale ambiguity в machine formats.                                        |
| Signs documented         | Положителен/отрицателен знак се определя от section contract, не от display.                              |
| No mixed currency totals | Контролни totals са групирани по currency.                                                                |
| Idempotent generate      | Същият idempotency key не създава втори export run/file.                                                  |
| Manifest                 | Package съдържа run_id, profile_version, period_id/revision, created_at, row counts, totals, file hashes. |

## **6.2 Export sections**

| **Section**            | **Минимални полета**                                                  | **Source**       |
|------------------------|-----------------------------------------------------------------------|------------------|
| RECEIPTS               | date, amount, currency, payer/enrollment refs, bank transaction ref   | Process A + Bank |
| REFUNDS                | date, amount, currency, enrollment/refund refs, outgoing bank ref     | Process A + Bank |
| SALES_DOCUMENTS        | document no/date/type, amount, currency, payer ref                    | Process A        |
| TRAINER_FEES           | trainer ref, assignment, period, gross/net/components, calculation id | Process B        |
| TRAINER_PAYOUTS        | date, amount, currency, trainer/assignment/payout refs                | Process B + Bank |
| EMPLOYER_CONTRIBUTIONS | period, trainer/assignment, amount, calculation/compliance refs       | Process B        |
| WITHHELD_TAX           | period, trainer/assignment, amount, compliance ref                    | Process B        |

## **6.3 Optional accounting mapping**

Baseline export е фактологичен. Ако по-късно счетоводителят поиска директен import към конкретен продукт, AccountingExportProfile.mapping_json може да добави account_code/cost_center/analytic_code mappings. Това трябва да е конфигурация, не hard-coded бизнес логика.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Без „магически“ статии<br />
</strong>Не генерираме счетоводни статии по предположение. Direct-journal export се добавя само след отделен mapping specification, тестови примери и одобрение от счетоводител.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **7. Команди и бизнес правила**

| **Команда**             | **Роля**            | **Основни проверки**                   | **Резултат**                      |
|-------------------------|---------------------|----------------------------------------|-----------------------------------|
| create_reporting_period | ADMIN / ACCOUNTANT  | Valid range; no duplicate revision     | OPEN period                       |
| prepare_period_review   | ACCOUNTANT          | Snapshot build succeeds                | REVIEW + issues                   |
| resolve_issue           | ACCOUNTANT          | Resolution note where required         | Issue RESOLVED/WAIVED             |
| lock_reporting_period   | ACCOUNTANT approver | No unresolved BLOCKING issues          | LOCKED snapshot                   |
| create_period_revision  | ACCOUNTANT approver | LOCKED period + reason                 | New OPEN revision; old SUPERSEDED |
| create_export_run       | ACCOUNTANT          | LOCKED period + active profile         | DRAFT run                         |
| validate_export_run     | ACCOUNTANT          | Schema/control totals/source integrity | VALIDATED                         |
| generate_export         | ACCOUNTANT          | VALIDATED + idempotency                | GENERATED + files/manifest        |
| mark_export_delivered   | ACCOUNTANT          | GENERATED                              | DELIVERED                         |
| supersede_export        | ACCOUNTANT approver | Replacement run generated              | Old SUPERSEDED                    |

## **7.1 Blocking conditions**

- Unallocated/partially allocated incoming bank transaction above configured threshold when included in period.

- Trainer payout/Refund marked paid but no reconciled outgoing bank transaction when policy requires reconciliation.

- Approved calculation referenced by export has been superseded/revised without explicit current-version selection.

- Currency missing or unsupported by export profile.

- Control totals mismatch between canonical lines and summary.

- Source changed after LOCKED cutoff and export has not been regenerated through a new revision.

- Missing required profile mapping for target schema.

## **7.2 Warning-only conditions**

- Optional payer/contact data missing when target export does not require it.

- Compliance record pending but section is informational only and profile permits pending status.

- Enrollment has future outstanding installments outside selected period.

- Course remains active while period reporting is generated.

# **8. Екрани и UX**

## **8.1 Company Dashboard**

Default екран за управител/счетоводител. Филтри: период, currency, Course. Cards показват operational KPIs, но всеки card има tooltip с точната дефиниция и drill-down.

| **Компонент**     | **Поведение**                                                                                          |
|-------------------|--------------------------------------------------------------------------------------------------------|
| Period selector   | Default current month; може custom range за preview, но final lock използва ReportingPeriod.           |
| Currency selector | Не смесва суми между валути.                                                                           |
| KPI cards         | Received cash, outstanding, overdue, trainer fees, payouts, contributions, tax, reconciliation issues. |
| Issue banner      | BLOCKING/WARNING count with link към Reconciliation.                                                   |
| Drill-down        | Всеки KPI води до source listing със source IDs.                                                       |

## **8.2 Reporting Periods**

- Списък с period range, type, revision, status, cutoff, locked by/date.

- Actions според state machine: Prepare review, Reopen, Lock, Create revision.

- Control totals panel и list на issues.

- Изрично показване: „Internal reporting lock — not statutory accounting close“.

## **8.3 Reconciliation Center**

- Филтри по issue type/severity/status/period.

- Issue detail показва source entity и връзка към Process A/B screen.

- Resolve/Waive изисква note; WAIVE изисква по-високо право.

- Няма директно редактиране на source amounts от този екран.

## **8.4 Export Center**

- Избор на LOCKED ReportingPeriod и AccountingExportProfile.

- Preview control totals и row counts преди generate.

- Validate → Generate → Download → Mark delivered.

- История на export runs с revision/profile schema version/hash/creator.

- При replacement се показва lineage: supersedes / superseded by.

## **8.5 Annual Pack**

- Избор на година и company.

- Preview checklist за completeness.

- Generate ZIP_PACKAGE с XLSX/CSV/PDF summaries + manifest.

- Файлът е отчетен пакет, не официална декларация.

# **9. API specification — high level**

Всички endpoints са под /api/v1. Backend е единственият собственик на правила, control totals, status transitions и export generation.

| **Method** | **Endpoint**                           | **Purpose**                          |
|------------|----------------------------------------|--------------------------------------|
| GET        | /company/dashboard                     | Operational dashboard projection     |
| GET        | /company/reports/courses               | Course operational summary           |
| GET        | /company/reports/reconciliation        | Reconciliation issue list/projection |
| POST       | /reporting-periods                     | Create OPEN period                   |
| POST       | /reporting-periods/{id}/prepare-review | Build snapshot/issues                |
| POST       | /reporting-periods/{id}/lock           | Lock approved snapshot               |
| POST       | /reporting-periods/{id}/reopen         | REVIEW → OPEN                        |
| POST       | /reporting-periods/{id}/revisions      | Create new revision from LOCKED      |
| GET        | /reporting-periods/{id}/control-totals | Snapshot totals by section/currency  |
| GET        | /reconciliation-issues                 | List/filter issues                   |
| POST       | /reconciliation-issues/{id}/resolve    | Resolve issue                        |
| POST       | /reconciliation-issues/{id}/waive      | Waive with permission/reason         |
| GET        | /accounting-export-profiles            | List profiles                        |
| POST       | /accounting-export-runs                | Create run                           |
| POST       | /accounting-export-runs/{id}/validate  | Validate run                         |
| POST       | /accounting-export-runs/{id}/generate  | Generate files, idempotent           |
| POST       | /accounting-export-runs/{id}/deliver   | Mark delivered                       |
| GET        | /accounting-export-runs/{id}/download  | Authorized file retrieval            |
| POST       | /annual-packs                          | Generate annual operational package  |

## **9.1 Error codes**

| **Code**                     | **HTTP** | **Значение**                                                                |
|------------------------------|----------|-----------------------------------------------------------------------------|
| PERIOD_OVERLAP_CONFLICT      | 409      | Duplicate/invalid active revision for same range.                           |
| PERIOD_NOT_REVIEWABLE        | 409      | Source/snapshot build failed.                                               |
| BLOCKING_ISSUES_EXIST        | 409      | Lock/export blocked by unresolved issues.                                   |
| PERIOD_LOCKED                | 409      | Attempt to mutate locked period.                                            |
| EXPORT_PROFILE_INVALID       | 422      | Missing/invalid mapping or schema config.                                   |
| EXPORT_SOURCE_DRIFT          | 409      | Source changed against locked/snapshotted facts.                            |
| CONTROL_TOTAL_MISMATCH       | 409      | Canonical line totals != summary.                                           |
| UNSUPPORTED_CURRENCY         | 422      | Profile cannot handle currency.                                             |
| EXPORT_ALREADY_GENERATED     | 200/409  | Idempotent replay returns existing result or conflict on differing payload. |
| ACCOUNTING_APPROVAL_REQUIRED | 403      | Current user lacks approval permission.                                     |

# **10. Background jobs и performance**

## **10.1 Jobs**

| **Job**                      | **Trigger**               | **Поведение**                                                         |
|------------------------------|---------------------------|-----------------------------------------------------------------------|
| build_reporting_snapshot     | prepare_review            | Reads consistent source snapshot, computes facts/totals/issues.       |
| refresh_dashboard_projection | event/debounce            | Refreshes materialized read model; never source-of-truth.             |
| generate_accounting_export   | explicit command          | Builds canonical lines → file(s) → hash manifest → GeneratedDocument. |
| generate_annual_pack         | explicit command          | Produces annual package from locked/reconciled source periods.        |
| detect_source_drift          | scheduled / before export | Compares source hashes/updated_at against cutoff/snapshot.            |
| reconciliation_scan          | scheduled                 | Creates/updates ReconciliationIssue based on current rules.           |

## **10.2 Consistency strategy**

- Preview dashboard може да е eventually consistent до кратък интервал.

- Prepare/Lock/Generate операции използват database transaction/isolation или explicit snapshot watermark.

- Final export не чете произволно „live“ данни след validation; използва locked snapshot/canonical lines.

- Long-running generate се изпълнява като background job с status polling, но command остава idempotent.

- Large exports се stream-ват към object/file storage, не се държат изцяло в web worker memory.

# **11. Security, permissions и audit**

## **11.1 Permission set**

| **Permission**         | **ADMIN**         | **ACCOUNTANT**  |
|------------------------|-------------------|-----------------|
| REPORT_VIEW            | Да                | Да              |
| REPORT_PERIOD_CREATE   | Да                | Да              |
| REPORT_PERIOD_REVIEW   | По policy         | Да              |
| ACCOUNTING_APPROVE     | По policy / owner | Да              |
| EXPORT_PROFILE_EDIT    | Да                | Да/ограничено   |
| EXPORT_GENERATE        | Да/по policy      | Да              |
| EXPORT_DELIVER         | Преглед           | Да              |
| RECONCILIATION_RESOLVE | Да                | Да              |
| RECONCILIATION_WAIVE   | По-високо право   | По-високо право |

## **11.2 Audit events**

- REPORTING_PERIOD_CREATED / REVIEW_PREPARED / LOCKED / REOPENED / REVISION_CREATED.

- RECONCILIATION_ISSUE_RESOLVED / WAIVED.

- EXPORT_PROFILE_CREATED / UPDATED / DEACTIVATED.

- EXPORT_RUN_CREATED / VALIDATED / GENERATED / DELIVERED / SUPERSEDED.

- ANNUAL_PACK_GENERATED / DOWNLOADED (ако policy изисква download audit).

- Всеки event съдържа actor, timestamp, entity IDs, reason при privileged override и correlation_id.

## **11.3 Sensitive data minimization**

Company reports/export трябва да включват минимално необходимите лични данни. По подразбиране UI използва display names/business refs и маскирани identifiers. ЕГН/IBAN се включват в export само когато profile изрично го изисква и потребителят има съответното permission.

# **12. Idempotency, versioning и корекции**

## **12.1 Idempotency**

- create export run: client idempotency key prevents duplicates.

- generate export: repeated request with same run/profile/snapshot returns same GeneratedDocument or same job result.

- annual pack: key = company + year + source revision set + profile version.

- background reconciliation issue creation uses deterministic fingerprint to avoid duplicate OPEN issues.

## **12.2 Корекция след export**

1\. Грешката се коригира в Process A/B, не в export row.

2\. Ако периодът е OPEN/REVIEW, snapshot се rebuild-ва.

3\. Ако периодът е LOCKED, създава се new ReportingPeriod revision; старият се маркира SUPERSEDED.

4\. Създава се replacement AccountingExportRun върху новата revision.

5\. Старият export остава достъпен като immutable audit artifact и се маркира SUPERSEDED.

6\. Ако е бил DELIVERED, UI изисква reason и показва, че replacement трябва да бъде предаден на счетоводството.

# **13. Тестова стратегия и acceptance criteria**

## **13.1 Unit tests**

- KPI calculators with exact source fixtures and currencies.

- Control total grouping by section/currency.

- Period state machine and permission guards.

- Export profile validation and field mapping.

- Canonical line serialization and deterministic hashing.

- Reconciliation issue fingerprinting/severity rules.

- Source drift detection.

- Idempotency behavior.

## **13.2 Integration tests**

| **ID**  | **Сценарий**                                    | **Очакван резултат**                                              |
|---------|-------------------------------------------------|-------------------------------------------------------------------|
| C-IT-01 | Incoming allocations in A + trainer payout in B | Dashboard totals equal source facts; drill-down source IDs valid. |
| C-IT-02 | Prepare period with unallocated bank tx         | REVIEW created + BLOCKING/WARNING issue per policy.               |
| C-IT-03 | Attempt lock with BLOCKING issue                | 409 BLOCKING_ISSUES_EXIST.                                        |
| C-IT-04 | Resolve issue + lock                            | LOCKED with cutoff/control totals.                                |
| C-IT-05 | Generate same export twice same idempotency key | Single run/file; repeated response returns same resource.         |
| C-IT-06 | Source change after locked cutoff               | Drift detected; old period/export not silently changed.           |
| C-IT-07 | Correction after delivered export               | New period revision + replacement run; old run SUPERSEDED.        |
| C-IT-08 | Two currencies in period                        | Separate totals; no mixed currency sum.                           |
| C-IT-09 | User without ACCOUNTING_APPROVE locks period    | 403\.                                                             |
| C-IT-10 | Export row selected                             | Can trace source_type/source_id to source entity.                 |

## **13.3 Acceptance criteria за Process C v0.1**

- Управителят може да види operational company dashboard без ръчно въвеждане на суми.

- Всяка показана/експортирана финансова сума може да бъде проследена до source record.

- System distinguishes received cash, outstanding, approved trainer fee, paid payout and compliance amounts.

- ReportingPeriod може да се preview-не, review-не, lock-не и version-не без destructive unlock.

- Accounting export е versioned, idempotent, с control totals и manifest.

- Корекция след export не изменя стария artifact; създава revision/replacement lineage.

- Няма direct editing на A/B financial facts от Process C.

- Няма смесване на валути в totals.

- Role/approval rules и audit events са покрити от integration tests.

# **14. Препоръчителен ред за имплементация**

1\. Добавяне на ReportingPeriod + state machine + migrations.

2\. Read-model queries за core company KPIs с точни source references.

3\. ReconciliationIssue engine за най-критичните issue types.

4\. Company Dashboard + drill-down API/UI.

5\. Prepare REVIEW + control totals + data cutoff.

6\. LOCKED snapshot + revision semantics.

7\. AccountingExportProfile model + validation.

8\. Canonical export line builder + control totals.

9\. CSV/XLSX export + manifest + GeneratedDocument integration.

10\. ExportRun state machine + idempotency + download/audit.

11\. Annual operational pack.

12\. Performance/materialized views only after profiling, без premature optimization.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Vertical slice за първа имплементация<br />
</strong>Първият end-to-end slice трябва да е: source data from A/B → GET /company/dashboard → UI KPI cards → drill-down source list → Audit/permissions. След това се добавя ReportingPeriod REVIEW/LOCK, и чак тогава export engine.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **15. Definition of Done за Process C**

| **Категория** | **DoD**                                                                           |
|---------------|-----------------------------------------------------------------------------------|
| Domain        | Entities/statuses/constraints са в Domain Model v0.2 и migrations.                |
| Backend       | Rules са в domain/service layer; controllers не съдържат accounting logic.        |
| API           | OpenAPI contract, error codes, pagination/filtering за listings.                  |
| Frontend      | Dashboard, periods, reconciliation, exports; no direct financial fact edits.      |
| Exports       | Versioned profile, control totals, manifest, source trace, idempotency.           |
| Security      | RBAC, minimized PII, audit events, authorized downloads.                          |
| Testing       | Unit + integration acceptance scenarios green.                                    |
| Operations    | Generated files in managed storage, backup included, logs без sensitive payloads. |
| Documentation | Profile schema semantics, KPI definitions и correction workflow документирани.    |

# **16. Решения, които остават за следваща спецификация**

Следните точки не трябва да се измислят по време на coding; те изискват отделно решение/пример от счетоводителя или целевия accounting product:

- Конкретен import формат на счетоводния софтуер (ако ще има директен import).

- Нужни счетоводни account/cost-center mappings и аналитичности.

- Точен event date/effective period mapping за всяка секция при accounting import.

- Кои PII полета са необходими за конкретния target export.

- Дали reporting periods са месечни по подразбиране и каква е policy за cutoff/lock.

- Threshold/policy кое reconciliation issue е BLOCKING срещу WARNING.

- Нужно ли е digitally signed export package или достатъчни hashes/audit.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Следващ технически документ<br />
</strong>След Process C логичният следващ слой е 06 — Shared Application Contracts: API conventions, authentication/RBAC, audit contract, error model, idempotency, pagination, file handling и background jobs. Той ще обедини правилата, които A/B/C използват общо.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>
