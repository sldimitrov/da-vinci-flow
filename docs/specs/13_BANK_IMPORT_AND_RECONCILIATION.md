**13 — BANK IMPORT & RECONCILIATION**

**Импорт на банкови извлечения, matching, allocation и финансово reconciliation**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                                                     |
|----------------------|--------------------------------------------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                                                              |
| Статус               | Baseline за banking/reconciliation implementation                                                                                                |
| Дата                 | 23.09.2026                                                                                                                                       |
| MVP вход             | Файлов импорт на CSV/XLSX/банков export; без direct bank API.                                                                                    |
| MVP reconciliation   | Manual confirmation of allocations/links; matching engine дава ranked suggestions, но не auto-post-ва финансови факти.                           |
| Обхват               | BankAccount, BankImportBatch, BankTransaction, PaymentAllocation; OUT reconciliation към Refund и TrainerPayout.                                 |
| Родителски документи | 02 Domain; 04 Process A; 06 Shared Contracts; 07 DB; 08 API; 09 Security; 12 UI/UX.                                                              |
| Ключов принцип       | Импортираната банковa транзакция е immutable факт. Грешно reconciliation се коригира с reversal/unlink workflow, не с редакция на банковия факт. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Baseline decision<br />
</strong>В v0.1 matching engine НЕ създава автоматично PaymentAllocation. Той ранжира предложения и обяснява защо. Финансовото разпределение се създава едва след explicit confirmation от разрешен потребител.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел и граници**

Този документ конкретизира банковия слой на приложението: как се приемат извлечения, как всеки банков ред се нормализира и deduplicate-ва, как се предлага съпоставяне към записвания/вноски, как се потвърждават allocations и как изходящи транзакции се свързват към refunds и trainer payouts. Той не променя бизнес правилата на Process A/B, а прави тяхната финансова реализация детерминистична и audit-able.

## **1.1 В обхвата**

- Фирмени BankAccount records и избор на сметка при импорт.

- Upload и async processing на банков export.

- Parser adapter contract и canonical normalization.

- Source checksum и transaction fingerprint duplicate protection.

- IN reconciliation към Enrollment/Installment/CREDIT чрез PaymentAllocation.

- OUT reconciliation към Refund и TrainerPayout.

- Manual matching UI с ranked suggestions и allocation preview.

- Reversal, IGNORE, exception handling, audit, metrics и tests.

## **1.2 Извън обхвата**

- Direct Open Banking/PSD2 connector и автоматично изтегляне на движения.

- Иницииране на банкови преводи от приложението.

- Card/POS/acquirer settlements.

- FX conversion между валути; v0.1 изисква еднаква валута между transaction и obligation.

- Пълно счетоводно bank reconciliation по счетоводни сметки; Process C получава само operational facts/exports.

# **2. Непроменими инварианти**

| **ID**    | **Инвариант**                                         | **Implementation consequence**                                                                   |
|-----------|-------------------------------------------------------|--------------------------------------------------------------------------------------------------|
| BR-INV-01 | BankTransaction е immutable банков факт.              | booking/value date, amount, currency, direction, reference и counterparty facts не се PATCH-ват. |
| BR-INV-02 | Import е idempotent на file и row ниво.               | source_checksum UNIQUE на account; fingerprint UNIQUE на account.                                |
| BR-INV-03 | Няма скрито matched състояние.                        | MATCHED изисква потвърден allocation/link или бъдеща изрично разрешена trusted policy.           |
| BR-INV-04 | Няма over-allocation.                                 | SUM(active IN allocations) \<= transaction.amount; проверката е под DB lock.                     |
| BR-INV-05 | Reversal не изтрива история.                          | Оригиналният PaymentAllocation остава; създава се REVERSAL.                                      |
| BR-INV-06 | OUT transaction има еднозначно business usage.        | Една outgoing bank transaction не може едновременно да плати Refund и TrainerPayout.             |
| BR-INV-07 | PII/IBAN са минимизирани.                             | Full IBAN encrypted; UI показва last4; raw import не влиза в logs.                               |
| BR-INV-08 | Всички confirm/reverse/ignore действия са audit-нати. | Actor, reason, request_id/correlation_id и source IDs се пазят.                                  |
| BR-INV-09 | Derived balances не се редактират.                    | Paid/outstanding/credit/reconciliation status се изчисляват от facts.                            |
| BR-INV-10 | External I/O не държи DB transaction.                 | Upload/worker parse извън long transaction; persistence се прави на кратки atomic batches.       |

# **3. Роли и permissions**

| **Действие**                     | **ADMIN**                   | **ACCOUNTANT**              | **SYSTEM**                |
|----------------------------------|-----------------------------|-----------------------------|---------------------------|
| Configure/activate BankAccount   | Да                          | Read                        | Не                        |
| Upload bank statement            | Да                          | Да                          | Worker handles processing |
| View bank transactions           | Да                          | Да                          | Да, service access        |
| View full counterparty IBAN      | Само narrow privileged flow | Само narrow privileged flow | No generic output         |
| Confirm IN allocation            | Да                          | Да                          | Не без trusted policy     |
| Reverse allocation               | Да                          | Да                          | Не                        |
| Ignore transaction               | Да                          | Да                          | Не                        |
| Reconcile Refund / TrainerPayout | Да                          | Да                          | Worker may suggest only   |
| Retry failed import job          | Да                          | Да                          | Scheduler/worker          |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Security boundary<br />
</strong>VPN + login + permission са отделни контроли. Скриването на бутон в UI никога не заменя backend authorization.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **4. Domain model и ownership**

| **Entity**        | **Owner / purpose**                                 | **Ключови полета от 07**                                                                             |
|-------------------|-----------------------------------------------------|------------------------------------------------------------------------------------------------------|
| BankAccount       | Company master за сметката, по която се импортира.  | company_id, encrypted IBAN/fingerprint/last4, bank_name, currency, status.                           |
| BankImportBatch   | Един import attempt/file.                           | bank_account_id, source_filename, source_checksum, imported_at/by, row_count, status, error_summary. |
| BankTransaction   | Нормализиран банков факт, shared между A/B.         | direction, dates, amount, currency, counterparty, reference, fingerprint, reconciliation_status.     |
| PaymentAllocation | IN transaction → Enrollment/Installment или CREDIT. | kind INSTALLMENT/CREDIT/REVERSAL; source; amount; reverses_allocation_id.                            |
| Refund            | Process A expected outgoing payment.                | amount/currency/status/bank_transaction_id.                                                          |
| TrainerPayout     | Process B expected outgoing payment.                | amount/currency/destination snapshot/status/bank_transaction_id.                                     |
| BackgroundJob     | Async import execution/retry.                       | job_type=BANK_IMPORT, status, progress, result_id, error code.                                       |
| AuditEvent        | Append-only action history.                         | actor/action/resource/request correlation; redacted metadata only.                                   |

## **4.1 Derived view**

app.v_bank_transaction_reconciliation е read-model source за UI/API: allocated_total, unallocated_amount и diagnostics. Reconciliation status трябва да се derivе/валидира от текущите active links, а не да се редактира свободно от client.

# **5. BankAccount и import profile**

## **5.1 BankAccount rules**

- Само ACTIVE BankAccount може да приема нов import.

- Account currency е canonical default; ако файлът съдържа различна валута, row се приема само ако parser/profile допуска multicurrency account. MVP default: reject currency mismatch.

- IBAN equality се проверява чрез HMAC fingerprint; full IBAN никога не е search field в plaintext.

- Един и същ company може да има много BankAccounts.

## **5.2 Parser adapter contract**

Конкретният банков формат не се hard-code-ва в domain service. Всеки parser adapter превежда source row към един canonical ParsedBankRow. Първият production adapter се избира след предоставяне на реален export от банката; generic CSV/XLSX mapping може да се използва за staging.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>ParsedBankRow {<br />
source_row_no: int<br />
external_transaction_id?: string<br />
direction: IN | OUT<br />
booking_date: date<br />
value_date?: date<br />
amount: Decimal # positive absolute amount<br />
currency: ISO4217<br />
counterparty_name?: string<br />
counterparty_iban?: string<br />
payment_reference?: string<br />
}<br />
<br />
ParserResult { rows: ParsedBankRow[]; rejected: RowIssue[]; parser_code; parser_version }</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

### **Parser requirements**

- Deterministic: еднакъв файл + еднаква parser version дават еднакви normalized rows.

- No business matching inside parser; parser само извлича и нормализира banking facts.

- Не допуска float за пари; използва Decimal.

- Не log-ва raw source row или full IBAN.

- Не променя sign semantics: canonical BankTransaction.amount е positive absolute amount, direction носи IN/OUT.

# **6. Import pipeline**

<img src="assets/13/media/image1.png" style="width:6.75in;height:0.43831in" />

*Фигура 1. Canonical file-import pipeline.*

1.  API приема bank_account_id + file + parser/profile code и създава BackgroundJob; endpoint връща 202.

2.  Преди async processing се изчислява SHA-256 source_checksum. Existing (bank_account_id, checksum) означава duplicate file: не се създава втори batch.

3.  Worker валидира размер, тип, malware policy и active account, след което избира parser adapter/version.

4.  Parser връща canonical rows и редови issues; raw файлът се пази само ако retention/security policy го разрешава.

5.  Всеки canonical row минава през normalization и fingerprint calculation.

6.  В кратка DB transaction се insert-ват новите BankTransaction facts; duplicate fingerprints се броят, но не се insert-ват втори път.

7.  Batch се завършва IMPORTED, PARTIAL или REJECTED и получава counters/error summary без PII.

8.  След commit се enqueue-ва matching job за новите transactions.

## **6.1 Batch status contract**

| **Status** | **Meaning**                                                                                                   | **UI**                                 |
|------------|---------------------------------------------------------------------------------------------------------------|----------------------------------------|
| IMPORTED   | Файлът е parse-нат; всички валидни rows обработени; може да има duplicate rows, но няма rejected source rows. | Success + imported/duplicate counters. |
| PARTIAL    | Има поне един accepted transaction и поне един rejected row/parser issue.                                     | Warning + review details.              |
| REJECTED   | Няма безопасен usable import: invalid format, account mismatch, unreadable source или всички rows rejected.   | Failure + retry/new profile action.    |

## **6.2 Counter contract**

UI/job result трябва да показва минимум: source_rows, created_transactions, duplicate_transactions, rejected_rows, in_count, out_count. Ако 07 schema остане без отделни counter columns, тези counters са result payload на BackgroundJob; при нужда от постоянна import analytics се добавят към BankImportBatch в следваща migration.

# **7. Normalization и fingerprint**

## **7.1 Canonical normalization**

| **Поле**                | **Normalization**                                                                           |
|-------------------------|---------------------------------------------------------------------------------------------|
| external_transaction_id | Trim; празно → NULL; не се case-fold-ва ако bank contract го счита case-sensitive.          |
| booking_date/value_date | ISO date; timezone не се добавя към date-only source facts.                                 |
| amount                  | Decimal quantized до currency precision; positive absolute value; нула е invalid.           |
| currency                | Uppercase ISO code.                                                                         |
| counterparty_name       | Unicode normalize + trim + collapse whitespace; не се използва самостоятелно за auto-match. |
| counterparty_iban       | Remove spaces, uppercase, validate checksum if structurally IBAN; encrypt + last4.          |
| payment_reference       | Unicode normalize, trim, collapse repeated whitespace; запазва human-readable text.         |
| direction               | Извежда се от bank debit/credit semantics; никога от знак след canonicalization.            |

## **7.2 Fingerprint strategy**

Fingerprint е детерминистичен SHA-256/HMAC-style digest върху canonical transaction identity. Ако банката дава стабилен external_transaction_id, той е най-силният input, но fingerprint остава account-scoped. При липса на stable ID се комбинират достатъчно source facts, за да се минимизира collision без да се включва mutable reconciliation metadata.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>fingerprint_input_v1 = join("|", [<br />
bank_account_id,<br />
external_transaction_id ?? "",<br />
booking_date, value_date ?? "",<br />
direction, amount_decimal_string, currency,<br />
normalized_counterparty_iban ?? "",<br />
normalized_reference ?? ""<br />
])<br />
<br />
fingerprint = SHA256("banktx:v1|" + fingerprint_input_v1)</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Versioning<br />
</strong>Fingerprint formula е protocol. Ако някога се промени, новата версия трябва да бъде versioned и мигрирана контролирано; не се преизчислява тихо върху исторически transactions.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **8. Matching engine**

<img src="assets/13/media/image2.png" style="width:6.7in;height:1.17574in" />

*Фигура 2. v0.1 matching: предложения, не автоматични финансови записи.*

## **8.1 Candidate signals**

| **Signal**                                                     | **Strength** | **Rule**                                                                 |
|----------------------------------------------------------------|--------------|--------------------------------------------------------------------------|
| Exact Enrollment code in payment_reference                     | VERY HIGH    | Unique exact token match; preferred candidate anchor.                    |
| Exact business reference generated for enrollment/payment plan | VERY HIGH    | Ако системата генерира canonical reference, parse exact token.           |
| Exact amount equals one outstanding installment                | MEDIUM       | Supporting signal only; сума сама не идентифицира човек.                 |
| Amount equals total outstanding for one enrollment             | MEDIUM       | Supporting signal.                                                       |
| Known payer IBAN fingerprint                                   | MEDIUM/HIGH  | Само ако payer IBAN е законно/оперативно съхранен и има unique relation. |
| Counterparty name similarity                                   | LOW          | Никога auto-confirm; използва се само за ranking/display.                |
| Booking date near due date                                     | LOW          | Supporting signal.                                                       |
| Course/payment reference tokens                                | LOW/MEDIUM   | Supporting signal; не е достатъчно самостоятелно.                        |

## **8.2 v0.1 confidence policy**

- Engine връща ranked suggestions с score band + machine-readable reasons.

- Няма AUTO_CONFIRMED allocations в v0.1; \`source=AUTO_CONFIRMED\` остава резервиран за бъдеща policy version.

- No viable candidate → transaction остава UNMATCHED.

- Exact reference може да постави candidate на първо място, но user вижда allocation preview и потвърждава.

- Engine никога не използва участник/платец име като единствено основание.

## **8.3 Suggestion response shape**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>MatchSuggestion {<br />
enrollment_id<br />
participant_display<br />
course_display<br />
score_band: VERY_HIGH | HIGH | MEDIUM | LOW<br />
reasons: [EXACT_ENROLLMENT_CODE, AMOUNT_INSTALLMENT_MATCH, ...]<br />
proposed_allocations: [{installment_id?, kind, amount}]<br />
resulting_unallocated_amount<br />
}<br />
<br />
GET /api/v1/bank-transactions/{id}/suggestions</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. PaymentAllocation engine**

<img src="assets/13/media/image3.png" style="width:6.55in;height:5.9644in" />

*Фигура 3. Един IN transfer може да бъде split-нат към няколко obligations и CREDIT.*

## **9.1 Atomic allocation command**

POST /bank-transactions/{id}/allocations приема една или повече proposed allocation lines в едно confirmation. Backend заключва BankTransaction и засегнатите Enrollment/Installment rows, преизчислява available/outstanding и записва allocations + audit atomically.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>CreateAllocationCommand {<br />
lines: [<br />
{ enrollment_id, installment_id?, kind: INSTALLMENT|CREDIT, amount }<br />
]<br />
reason?: string<br />
}<br />
<br />
Precondition: SUM(lines) &lt;= current_unallocated_amount<br />
Currency: transaction.currency == each enrollment currency</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **9.2 Allocation rules**

- INSTALLMENT line изисква installment да принадлежи на същия enrollment.

- INSTALLMENT amount не може да надвиши текущото outstanding на installment в baseline.

- CREDIT няма installment_id и държи остатъка на enrollment level.

- Една transaction може да съдържа allocations към повече от един Enrollment - напр. един фирмен платец плаща за няколко курсисти.

- Partial allocation е валиден: свободният remainder остава видим и reconciliation_status става PARTIAL.

- Overpayment не се скрива; излишъкът може да остане unallocated или да се запише explicit CREDIT след user confirmation.

## **9.3 Reversal**

Reverse не UPDATE-ва оригиналния allocation. Създава kind=REVERSAL с reverses_allocation_id и същата enrollment/installment lineage. Reversal reason е задължителен, а derived balances се преизчисляват от signed effects.

# **10. Reconciliation status derivation**

| **Direction** | **State** | **Derived condition**                                                            |
|---------------|-----------|----------------------------------------------------------------------------------|
| IN            | UNMATCHED | active allocated_total = 0 и не е IGNORE-нат.                                    |
| IN            | PARTIAL   | 0 \< active allocated_total \< transaction.amount.                               |
| IN            | MATCHED   | active allocated_total = transaction.amount.                                     |
| OUT           | UNMATCHED | Няма linked Refund/TrainerPayout и не е IGNORE-нат.                              |
| OUT           | MATCHED   | Има един валиден business link към PAID Refund или TrainerPayout.                |
| IN/OUT        | IGNORED   | Explicit Ignore command с reason + actor; не е substitute за duplicate handling. |

## **10.1 Ignore policy**

- IGNORE се използва за банкови движения извън обхвата на operational modules - такси, вътрешни движения, други business flows.

- Причината е задължителна; recommended reason_code + free text.

- Ignored transaction остава immutable bank fact и се вижда във reports/audit.

- IGNORE може да бъде reversed само чрез explicit unignore command с audit, ако API бъде добавен; директен PATCH status е забранен.

# **11. OUT reconciliation: Refund и TrainerPayout**

<img src="assets/13/media/image4.png" style="width:6.65in;height:0.49775in" />

*Фигура 4. Изходящото плащане се извършва извън приложението и после се доказва чрез imported OUT transaction.*

## **11.1 Shared validation**

| **Check**            | **Refund**                                      | **TrainerPayout**                                           |
|----------------------|-------------------------------------------------|-------------------------------------------------------------|
| direction            | OUT                                             | OUT                                                         |
| currency             | == refund.currency                              | == payout.currency                                          |
| amount               | == approved refund amount                       | == payout amount / approved net amount                      |
| company bank account | Transaction belongs to company account          | Transaction belongs to company account                      |
| business uniqueness  | Transaction not linked to another refund/payout | Transaction not linked to another refund/payout             |
| state                | Refund APPROVED                                 | Payout APPROVED/READY_FOR_PAYMENT according Process B guard |

## **11.2 Atomic link**

Reconcile command заключва BankTransaction и целевия Refund/Payout, проверява direction/currency/amount/business uniqueness, записва bank_transaction_id, paid_at/status и AuditEvent в една DB transaction. При retry Idempotency-Key връща същия result.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Cross-domain invariant<br />
</strong>Понеже Refund и TrainerPayout имат отделни FK колони, application service задължително проверява и двете таблици под lock преди link. Ако броят outgoing use-cases нарасне, може да се въведе общ bank_reconciliation_links entity в бъдеща schema revision.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **12. UI contract**

## **12.1 Bank Import screen**

| **Zone**       | **Content**                                                                                  |
|----------------|----------------------------------------------------------------------------------------------|
| Upload         | BankAccount selector, parser/profile selector, file picker, import action.                   |
| History        | Filename, account last4, imported_at/by, status, rows/created/duplicates/rejected, job link. |
| Failure detail | Stable error code + sanitized message; no raw row PII.                                       |
| Actions        | Retry only for failed job where safe; duplicate file shows existing batch link.              |

## **12.2 Bank Reconciliation split-pane**

| **Left pane**                                               | **Right pane**                                                     |
|-------------------------------------------------------------|--------------------------------------------------------------------|
| Unmatched/PARTIAL transaction list                          | Selected transaction summary + masked counterparty data.           |
| Filters: date, amount, currency, direction, account, status | Ranked suggestions with reasons.                                   |
| Reference text and free remainder                           | Allocation builder: enrollment/installment/CREDIT lines.           |
| Status badge and import batch link                          | Before/after preview: transaction remainder + enrollment balances. |
| Technical fingerprint hidden by default                     | Confirm / Reverse / Ignore actions based on allowed_actions.       |

## **12.3 UX safety**

- Confirmation screen показва exact transaction amount, chosen obligations и resulting remainder.

- No “Mark as paid” free-form button; payment state идва от allocation/link facts.

- No manual field for allocated_total/outstanding/reconciliation_status.

- Concurrent change → 409 и UI reloads fresh transaction before allowing new confirm.

- Full IBAN е masked; reveal only if separate privileged endpoint is ever justified.

# **13. API contract**

| **Method** | **Path**                                   | **Purpose**                                        | **Async**                            |
|------------|--------------------------------------------|----------------------------------------------------|--------------------------------------|
| POST       | /api/v1/bank-imports                       | Upload/import statement; Idempotency-Key required. | Yes → 202 JobRef                     |
| GET        | /api/v1/bank-transactions                  | Search reconciliation queue.                       | No                                   |
| GET        | /api/v1/bank-transactions/{id}             | Transaction detail/read model.                     | No                                   |
| GET        | /api/v1/bank-transactions/{id}/suggestions | Ranked match suggestions.                          | No or cached async if scale requires |
| POST       | /api/v1/bank-transactions/{id}/allocations | Confirm one or N allocation lines.                 | No; atomic command                   |
| POST       | /api/v1/payment-allocations/{id}/reverse   | Create REVERSAL.                                   | No                                   |
| POST       | /api/v1/bank-transactions/{id}/ignore      | Explicit ignore with reason.                       | No; add to 08 if not yet present     |
| POST       | /api/v1/refunds/{id}/reconcile             | Link OUT transaction to refund.                    | No                                   |
| POST       | /api/v1/payouts/{id}/reconcile             | Link OUT transaction to trainer payout.            | No                                   |
| GET        | /api/v1/jobs/{id}                          | Track bank import job.                             | No                                   |

## **13.1 BankTransaction read model**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>BankTransactionDetail {<br />
id, bank_account: {id, last4, bank_name}, import_batch_id,<br />
direction, booking_date, value_date, amount, currency,<br />
counterparty_display, counterparty_iban_last4, payment_reference,<br />
reconciliation_status, allocated_total, unallocated_amount,<br />
allocations[], outgoing_business_link?,<br />
allowed_actions[], created_at<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **13.2 Stable error codes**

| **Code**                        | **HTTP** | **Meaning**                                                               |
|---------------------------------|----------|---------------------------------------------------------------------------|
| BANK_ACCOUNT_INACTIVE           | 422      | Selected bank account cannot accept import.                               |
| BANK_IMPORT_DUPLICATE_FILE      | 409      | Same checksum already imported for account.                               |
| BANK_IMPORT_UNSUPPORTED_FORMAT  | 422      | No compatible parser/profile.                                             |
| BANK_IMPORT_REJECTED            | 422      | No usable transactions parsed.                                            |
| BANK_TX_NOT_FOUND               | 404      | Unknown transaction.                                                      |
| BANK_TX_DIRECTION_INVALID       | 422      | Command requires IN/OUT and received opposite.                            |
| ALLOCATION_EXCEEDS_TRANSACTION  | 409      | Requested sum exceeds current unallocated amount.                         |
| ALLOCATION_EXCEEDS_INSTALLMENT  | 409      | Requested INSTALLMENT amount exceeds outstanding.                         |
| ALLOCATION_CURRENCY_MISMATCH    | 409      | Transaction/enrollment currency mismatch.                                 |
| ALLOCATION_CONCURRENCY_CONFLICT | 409      | Balance changed since preview.                                            |
| ALLOCATION_ALREADY_REVERSED     | 409      | Reversal already exists.                                                  |
| BANK_TX_ALREADY_LINKED          | 409      | Outgoing transaction already consumed by payout/refund.                   |
| BANK_TX_AMOUNT_MISMATCH         | 409      | Outgoing amount mismatch.                                                 |
| BANK_TX_IGNORED                 | 409      | Ignored transaction cannot be allocated/linked until explicitly restored. |

# **14. Background jobs и retry**

| **Job**           | **Trigger**                   | **Retry policy**                                            | **Result**                           |
|-------------------|-------------------------------|-------------------------------------------------------------|--------------------------------------|
| BankImportJob     | POST /bank-imports            | Retry parser/system errors; never duplicate file/row facts. | BankImportBatch ID + counters.       |
| BankMatchJob      | After successful batch commit | Safe deterministic recompute; suggestions only.             | Suggestion cache/derived read state. |
| RefundMatchAssist | New OUT transactions          | Recompute suggestions; no automatic PAID.                   | Candidate links.                     |
| PayoutMatchAssist | New OUT transactions          | Recompute suggestions; no automatic PAID.                   | Candidate links.                     |

## **14.1 Worker guarantees**

- At-least-once execution is acceptable because file checksum + row fingerprint + Idempotency-Key make effects idempotent.

- Worker lease/heartbeat следва BackgroundJob contract от 07.

- Failure message е stable code + sanitized summary; raw file contents не се пишат в error logs.

- Job retry не създава нов BankImportBatch, ако съществува batch за same checksum; той resumes/reports existing result според implementation policy.

# **15. Concurrency и transaction boundaries**

| **Operation**           | **Locks / boundary**                                                                                                                              |
|-------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------|
| Persist imported row    | Short INSERT transaction; UNIQUE fingerprint handles races.                                                                                       |
| Confirm allocations     | SELECT FOR UPDATE BankTransaction + impacted Enrollment/Installment; validate current remainder/outstanding; insert all lines + audit atomically. |
| Reverse allocation      | Lock original allocation context + transaction + obligation; insert REVERSAL + audit.                                                             |
| Reconcile refund/payout | Lock OUT BankTransaction + target entity; validate uniqueness across both outgoing domains; update target + audit atomically.                     |
| Ignore transaction      | Lock transaction; reject if it has active financial usage; record reason/status + audit.                                                          |
| External file parse     | Outside long DB transaction; persistence after parse in bounded batches.                                                                          |

## **15.1 Isolation**

READ COMMITTED остава baseline. Hot financial commands rely on explicit row locks and invariants, а не на global SERIALIZABLE. Всеки request retry, който може да удвои financial effect, изисква Idempotency-Key.

# **16. Security, privacy и retention**

- Raw bank files се третират като confidential/high-sensitive stored files с restricted download permission.

- Full counterparty IBAN се encrypt-ва application-side; generic API/UI expose-ва last4 only.

- Payment reference може да съдържа лични данни: не се log-ва целият текст в structured application logs.

- Import error details показват row number + error code + redacted field hint, не raw row dump.

- Exports/diagnostics не съдържат encryption ciphertext или storage paths.

- Retention на raw import file се конфигурира отделно от immutable normalized BankTransaction facts; изтриване на raw file не изтрива банковите факти.

## **16.1 Recommended raw-file policy**

За v0.1 raw source file може да се пази ограничено време за troubleshooting/audit, след което автоматично да се purge-ва според Security/Privacy retention configuration. Конкретният срок не се hard-code-ва в банковия модул.

# **17. Audit и observability**

| **Event / metric**        | **Минимални данни**                                                                                                            |
|---------------------------|--------------------------------------------------------------------------------------------------------------------------------|
| BankImportRequested       | actor, account_id, sanitized filename, checksum prefix/hash ref, job_id.                                                       |
| BankImportCompleted       | batch_id, created/duplicate/rejected counters, duration, parser code/version.                                                  |
| PaymentAllocated          | transaction_id, allocation ids, enrollment/installment ids, amounts, source=MANUAL/IMPORT_ASSISTED.                            |
| PaymentAllocationReversed | original id, reversal id, reason code/text summary.                                                                            |
| BankTransactionIgnored    | transaction id, reason, actor.                                                                                                 |
| Refund/PayoutReconciled   | target id, transaction id, amount/currency, actor.                                                                             |
| Metrics                   | import success rate, parser rejects, duplicate rate, unmatched count/amount, median time-to-match, partial count, failed jobs. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No PII in telemetry<br />
</strong>Metrics и operational logs използват IDs/counters. Names, references, full IBAN, raw rows и document payloads не се export-ват към telemetry.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **18. Acceptance tests**

| **ID** | **Scenario**                               | **Expected**                                                                                             |
|--------|--------------------------------------------|----------------------------------------------------------------------------------------------------------|
| BR-T01 | Fresh valid import                         | Batch IMPORTED; transactions created; match job queued.                                                  |
| BR-T02 | Same file twice                            | Second request creates no duplicate batch/facts; returns/links existing result per idempotency contract. |
| BR-T03 | Same transaction in different file         | Fingerprint prevents duplicate BankTransaction.                                                          |
| BR-T04 | Partial parser success                     | Valid rows persisted; batch PARTIAL; rejected rows counted.                                              |
| BR-T05 | Invalid format                             | Batch/job fails safely; no transactions inserted.                                                        |
| BR-T06 | Exact enrollment code suggestion           | Correct enrollment ranks first with explicit reason; no allocation before confirm.                       |
| BR-T07 | Name-only ambiguity                        | No trusted match; remains UNMATCHED/manual.                                                              |
| BR-T08 | Split one transfer across two installments | Two allocations committed atomically; remainder correct.                                                 |
| BR-T09 | One transfer for two enrollments           | Multiple enrollment allocations accepted when valid; totals bounded by transaction amount.               |
| BR-T10 | Partial allocation                         | Transaction status PARTIAL; free remainder visible.                                                      |
| BR-T11 | Overpayment credit                         | Excess can be explicit CREDIT; no hidden paid state.                                                     |
| BR-T12 | Over-allocation race                       | One command wins; second gets 409 without negative remainder.                                            |
| BR-T13 | Reverse allocation                         | Original retained; REVERSAL restores balances.                                                           |
| BR-T14 | Wrong currency                             | Allocation rejected.                                                                                     |
| BR-T15 | Refund reconcile                           | Only matching OUT amount/currency links; refund becomes PAID.                                            |
| BR-T16 | Payout reconcile                           | Only matching OUT amount/currency links; payout becomes PAID.                                            |
| BR-T17 | Reuse same OUT tx                          | Second refund/payout link rejected.                                                                      |
| BR-T18 | Ignore used transaction                    | Rejected if active allocation/link exists.                                                               |
| BR-T19 | Privacy                                    | Generic read never returns full IBAN/raw file.                                                           |
| BR-T20 | Audit                                      | Every confirm/reverse/ignore/reconcile has correlated AuditEvent.                                        |
| BR-T21 | Job retry                                  | Retry after worker failure creates no duplicate bank facts.                                              |
| BR-T22 | UI concurrency                             | Stale preview/confirm gets 409 and reload flow.                                                          |

# **19. Schema/API deltas спрямо 07/08**

Следните точки са конкретизации, които трябва да бъдат внесени в следваща revision на 07/08 преди coding freeze. Те не променят основния domain model.

| **Delta**                   | **Reason**                                                | **Recommended implementation**                                                                              |
|-----------------------------|-----------------------------------------------------------|-------------------------------------------------------------------------------------------------------------|
| Parser provenance           | Трябва да знаем с коя parser version е произведен import. | Добави parser_code + parser_version към BankImportBatch или immutable job result referenced by batch.       |
| Raw source file reference   | Troubleshooting/audit без filesystem paths.               | Optional stored_file_id FK в BankImportBatch; retention може да purge-не file record/content според policy. |
| Import counters             | UI history трябва да показва created/duplicate/rejected.  | Persistent columns или sanitized result_json; предпочитано typed columns ако analytics е нужна.             |
| Ignore command              | 08 няма explicit endpoint.                                | Добави POST /bank-transactions/{id}/ignore с reason; direct PATCH status забранен.                          |
| Transaction detail endpoint | UI workspace има нужда от detail read model.              | Добави GET /bank-transactions/{id} ако не е implicit в list contract.                                       |
| Suggestion reasons          | Explainability.                                           | Stable reason enum in API; score band, not opaque ML score only.                                            |
| Cross-domain OUT uniqueness | Refund/Payout tables имат отделни FK.                     | Application lock/check in v0.1; consider shared reconciliation link entity only if more use-cases appear.   |

# **20. Implementation order**

| **Step** | **Deliverable**                                                                                    |
|----------|----------------------------------------------------------------------------------------------------|
| 1        | BankAccount CRUD/read permissions + masking/encryption tests.                                      |
| 2        | Stored file/upload plumbing + BankImportJob skeleton.                                              |
| 3        | First parser adapter + canonical ParsedBankRow + normalization unit tests.                         |
| 4        | Source checksum + BankImportBatch + transaction fingerprint + duplicate integration tests.         |
| 5        | Bank transaction list/detail read models + v_bank_transaction_reconciliation.                      |
| 6        | Matching engine v0.1: exact reference + amount/date/payer supporting signals; explanation reasons. |
| 7        | Manual allocation command + locking + split allocation + CREDIT.                                   |
| 8        | Reversal + derived paid/outstanding/reconciliation status.                                         |
| 9        | Bank Import and Reconciliation UI split-pane.                                                      |
| 10       | OUT reconciliation for Refund and TrainerPayout + cross-domain uniqueness.                         |
| 11       | Ignore workflow + diagnostics + metrics/audit hardening.                                           |
| 12       | E2E suite with realistic anonymized bank fixtures; load/performance sanity.                        |

## **20.1 First vertical slice**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Vertical slice<br />
</strong>ACTIVE BankAccount → upload one small statement → create one IN BankTransaction → exact Enrollment code suggestion → user confirms one INSTALLMENT allocation → Enrollment derived paid/outstanding updates → transaction MATCHED → AuditEvent visible.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **21. Definition of Done**

- Един и същ source file и един и същ transaction не могат да създадат duplicate financial facts.

- BankTransaction source facts са immutable и чувствителните banking values са защитени според 09.

- Parser adapters са versioned, deterministic и независимо unit-testable.

- User може да reconcile-не partial, split и multi-enrollment incoming transfers без ръчно редактиране на derived balances.

- Всяко allocation/reversal/outgoing link е atomic, idempotent и audit-able.

- OUT refunds/payouts не могат да използват една и съща bank transaction два пъти.

- UI ясно различава UNMATCHED, PARTIAL, MATCHED и IGNORED и никога не показва matched без fact evidence.

- Background jobs са retry-safe; failures не leak-ват raw bank data.

- Acceptance suite BR-T01..BR-T22 е зелена в CI и critical concurrency tests работят срещу реален PostgreSQL.

- OpenAPI и generated TypeScript client включват final banking endpoints/error codes, а 07/08 deltas са приложени преди production release.
