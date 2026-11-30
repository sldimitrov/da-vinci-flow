**04 — PROCESS A**

**Курсисти и приходи**

Програмистка спецификация • v0.1

| **Параметър**          | **Стойност**                                                                       |
|------------------------|------------------------------------------------------------------------------------|
| Версия                 | 0.1                                                                                |
| Статус                 | Baseline за имплементация на Process A                                             |
| Дата                   | 23.09.2026                                                                         |
| Родителски документ    | 01 — Архитектура и концепция v0.1                                                  |
| Domain model           | 02 — DOMAIN MODEL v0.1                                                             |
| Основен aggregate root | Enrollment                                                                         |
| MVP модел              | Без портал за курсист; банкови преводи; 1 или N вноски; автоматично reconciliation |
| Свързани процеси       | Course core; Process C за фирмени справки и accounting export                      |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Ключова цел<br />
</strong>Една регистрация да се създаде веднъж и от нея системата да управлява договорената цена, плана за плащане, реалните банкови постъпления, разпределението им към вноски, задълженията и финансовото приключване — без ръчно преписване на една и съща информация.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, граници и принципи**

Process A управлява административната и приходната страна на курса: курсист, евентуален външен платец, записване в конкретен курс, договорена цена, план на вноските, банкови плащания, reconciliation, фактуриране когато е приложимо, анулиране/възстановяване и финансово приключване.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не е LMS и няма participant portal<br />
</strong>Системата не пази присъствия, задачи, учебни материали или резултати. Курсистът няма login и не вижда свои плащания в приложението. Това е вътрешна административна система.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **1.1 В обхвата**

- Мастер профил на Participant с минимални лични данни.

- Отделен Payer, когато плаща друго физическо лице или организация.

- Enrollment към Course с immutable договорена price snapshot.

- PaymentPlan с 1 или произволен брой Installment редове.

- Импорт на банкови извлечения и idempotent BankTransaction records.

- Автоматично/полуавтоматично matching на входящи плащания.

- PaymentAllocation, позволяващ един превод да покрива много вноски и една вноска да бъде покрита от много преводи.

- Derived статуси: неплатено, частично, платено, просрочено, надплатено/неразпределено.

- Фактура/кредитно известие или друг продажбен документ, само когато правилата/клиентът го изискват.

- Отказ/анулиране и refund workflow с човешко одобрение.

- Audit, permissions, exports и данни за Process C.

## **1.2 Извън обхвата**

- Присъствия, задачи, материали, LMS и учебни резултати.

- Профил/портал/login за курсиста.

- Плащане с карта/POS/наложен платеж в baseline; MVP приема банков кредитен превод по фирмен IBAN.

- Автоматично връщане на средства чрез bank API без човешко одобрение.

- Пълно счетоводно осчетоводяване и данъчна главна книга.

- Маркетинг CRM, кампании и lead management.

## **1.3 Непроменими архитектурни принципи**

| **ID**   | **Принцип**           | **Изискване**                                                                                        |
|----------|-----------------------|------------------------------------------------------------------------------------------------------|
| A-INV-01 | Enrollment is source  | Всички суми и статуси се извеждат от Enrollment + PaymentPlan + BankTransaction + PaymentAllocation. |
| A-INV-02 | No payment columns    | Няма „Плащане 1/2/3“ колони. Всяка вноска и всяка транзакция е отделен ред.                          |
| A-INV-03 | Bank facts immutable  | Импортирана BankTransaction не се редактира; грешки в разпределението се коригират чрез reversal.    |
| A-INV-04 | Price snapshot        | Enrollment.agreed_price не следва бъдещи промени на Course.standard_price.                           |
| A-INV-05 | Derived balances      | Платено/остатък/просрочено не се въвеждат ръчно.                                                     |
| A-INV-06 | Payer != Participant  | Платецът е отделен обект и може да е различен от курсиста.                                           |
| A-INV-07 | Rule-driven documents | Изискването за фактура/документ се определя по правила и event context, не само по checkbox.         |
| A-INV-08 | Traceability          | Всяка промяна на цена, план, cancellation, allocation, refund и final document създава AuditEvent.   |

# **2. Актьори, роли и отговорности**

| **Действие**                                 | **ADMIN** | **ACCOUNTANT**   | **SYSTEM**                           |
|----------------------------------------------|-----------|------------------|--------------------------------------|
| Създава Participant/Payer                    | Да        | Преглед          | Duplicate checks                     |
| Създава Enrollment                           | Да        | Преглед          | Генерира code/default price          |
| Задава цена/отстъпка                         | Да        | Преглед          | Валидира                             |
| Създава/променя PaymentPlan преди activation | Да        | Преглед          | Генерира installments                |
| Импортира банков файл                        | Да        | Да               | Parser + dedupe                      |
| Предлага match                               | Преглед   | Преглед          | Matching engine                      |
| Потвърждава allocation                       | Да        | Да               | Валидира balances                    |
| Издава/финализира sales document             | Подготвя  | Да/според policy | Document engine                      |
| Одобрява cancellation/refund                 | Да        | Проверка         | Изчислява settlement proposal        |
| Маркира refund като paid                     | Да        | Да               | Reconcile outgoing transaction       |
| Financial close                              | Да        | Да               | Валидира zero outstanding/open cases |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Human control<br />
</strong>Системата може да match-ва и да предлага действия, но cancellation, refund и окончателен финансов документ не се считат за одобрени без потребител с подходящо право.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Process A — общ поток и state machine**

<img src="assets/04/media/image1.png" style="width:6.5in;height:9.37437in" />

Workflow статусът на Enrollment описва административния жизнен цикъл. Платежният статус е отделен derived projection и никога не се кодира в Enrollment.status.

<img src="assets/04/media/image2.png" style="width:6.5in;height:2.09057in" />

## **3.1 Enrollment статуси**

| **Статус** | **Значение**                                                              | **Допустими следващи** |
|------------|---------------------------------------------------------------------------|------------------------|
| DRAFT      | Записът се подготвя; цена/платец/план могат да се коригират.              | ACTIVE / CANCELLED     |
| ACTIVE     | Записването е валидно и планът за плащане е активиран.                    | CLOSED / CANCELLED     |
| CLOSED     | Финансово приключен enrollment; няма отворени задължения/credits/refunds. | —                      |
| CANCELLED  | Enrollment е анулиран след записан settlement.                            | —                      |

## **3.2 Derived payment status**

| **Статус**        | **Условие**                                                                           |
|-------------------|---------------------------------------------------------------------------------------|
| UNPAID            | net_applied = 0 и има дължими installments.                                           |
| PARTIAL           | 0 \< net_applied \< settlement_due.                                                   |
| PAID              | net_applied = settlement_due и няма просрочено/отворено refund case.                  |
| OVERPAID / CREDIT | net_received \> settlement_due; излишъкът е enrollment-level credit/unapplied amount. |
| OVERDUE           | Има installment с due_date \< today и outstanding \> 0.                               |
| REFUND_PENDING    | Одобрен Refund без reconciled outgoing BankTransaction.                               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Важно<br />
</strong>Payment status може да комбинира флагове (например PARTIAL + OVERDUE). UI не трябва да принуждава системата към един enum, ако бизнес фактите са ортогонални.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **4. Domain delta спрямо 02 — DOMAIN MODEL**

Process A уточнява няколко области, оставени отворени в 02. Тези промени трябва да бъдат върнати в Domain Model v0.2 преди production migrations.

## **4.1 Enrollment.status се разширява с DRAFT**

Baseline в 02 имаше ACTIVE / CANCELLED / CLOSED. За коректна имплементация е нужен DRAFT, за да може price/plan да се валидира преди активиране.

## **4.2 PaymentAllocation — enrollment-level credit**

| **Поле**       | **Промяна / правило**                                                          |
|----------------|--------------------------------------------------------------------------------|
| enrollment_id  | Нов required FK. Allocation винаги принадлежи към един Enrollment.             |
| installment_id | Става nullable. Required при kind=INSTALLMENT.                                 |
| kind           | INSTALLMENT / CREDIT / REVERSAL.                                               |
| amount         | Положителен; REVERSAL сочи оригиналния allocation чрез reverses_allocation_id. |
| source         | AUTO_CONFIRMED / MANUAL / IMPORT_ASSISTED за audit/analytics.                  |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Защо CREDIT<br />
</strong>Ако курсист преведе повече от дължимото, остатъкът трябва да остане свързан с конкретния Enrollment, а не като анонимен свободен остатък по BankTransaction.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **4.3 Нов entity: EnrollmentCancellation**

| **Поле**              | **Тип**       | **Правило**                                                                |
|-----------------------|---------------|----------------------------------------------------------------------------|
| id                    | UUID          | PK                                                                         |
| enrollment_id         | UUID FK       | Един финален settlement за cancellation в MVP.                             |
| reason_code           | enum          | CUSTOMER_REQUEST / DUPLICATE / COURSE_CANCELLED / ADMIN_CORRECTION / OTHER |
| reason_text           | text          | Optional details.                                                          |
| original_agreed_price | numeric(18,2) | Snapshot.                                                                  |
| retained_amount       | numeric(18,2) | Сума, която остава дължима/задържана според одобреното решение.            |
| refund_due            | numeric(18,2) | Изчислена сума за връщане.                                                 |
| status                | enum          | DRAFT / APPROVED / SETTLED / CANCELLED                                     |
| approved_at/by        | timestamp+FK  | Human control point.                                                       |

## **4.4 Нов entity: Refund**

| **Поле**                  | **Тип**          | **Правило**                                    |
|---------------------------|------------------|------------------------------------------------|
| id                        | UUID             | PK                                             |
| enrollment_id             | UUID FK          | Source enrollment.                             |
| cancellation_id           | UUID FK nullable | Optional source settlement.                    |
| refund_type               | enum             | OVERPAYMENT / CANCELLATION / CORRECTION        |
| amount                    | numeric(18,2)    | \> 0                                           |
| currency                  | char(3)          | Same currency.                                 |
| destination_iban_snapshot | encrypted        | Попълва се само ако реално е нужно.            |
| status                    | enum             | PLANNED / APPROVED / PAID / FAILED / CANCELLED |
| bank_transaction_id       | UUID FK nullable | Outgoing transaction after reconciliation.     |

## **4.5 Нов entity: SalesDocument**

| **Поле**              | **Тип**          | **Правило**                                           |
|-----------------------|------------------|-------------------------------------------------------|
| id                    | UUID             | PK                                                    |
| enrollment_id         | UUID FK          | Към enrollment.                                       |
| payer_id              | UUID FK nullable | Snapshot source; SELF може да е participant data.     |
| document_type         | enum             | INVOICE / CREDIT_NOTE / OTHER                         |
| source_event_type     | enum             | ADVANCE_PAYMENT / SERVICE_EVENT / CORRECTION / REFUND |
| source_event_id       | UUID/text        | Идентификатор на payment/event.                       |
| number                | varchar          | Уникален според numbering policy.                     |
| issue_date            | date             | Дата на издаване.                                     |
| amount                | numeric(18,2)    | Document amount.                                      |
| currency              | char(3)          | Currency.                                             |
| status                | enum             | DRAFT / FINAL / VOID                                  |
| generated_document_id | UUID FK          | Final PDF/document.                                   |
| legal_rule_set_id     | UUID FK          | Rule snapshot for requirement/treatment.              |

# **5. Данни и prerequisites преди activation**

## **5.1 Participant — minimum completeness**

| **Поле**               | **Задължително** | **Правило**                           |
|------------------------|------------------|---------------------------------------|
| first_name / last_name | Да               | Non-empty; normalized whitespace.     |
| email                  | Не               | Ако е наличен, валиден формат.        |
| phone                  | Не               | Normalized; не е уникален identifier. |
| personal identifier    | Не               | Baseline не събира ЕГН.               |
| status                 | Да               | ACTIVE за ново записване.             |

Duplicate detection е помощна функция, не hard unique constraint върху имена/email/телефон. Системата може да показва потенциални съвпадения, но потребителят решава дали е същото лице.

## **5.2 Payer**

| **Сценарий**         | **payer_mode** | **Какво се пази**                                                                     |
|----------------------|----------------|---------------------------------------------------------------------------------------|
| Курсистът плаща сам  | SELF           | payer_id може да е NULL; billing snapshot при document event се взема от Participant. |
| Друго физическо лице | EXTERNAL       | Payer.type=PERSON; display_name + контакт при нужда.                                  |
| Фирма/организация    | EXTERNAL       | Payer.type=ORGANIZATION; identifier и billing data според документния процес.         |

## **5.3 Enrollment activation prerequisites**

- Course.status е OPEN или ACTIVE и приема записвания според policy.

- Participant е ACTIVE.

- Payer данните са достатъчни за избрания payer_mode.

- list_price_snapshot, discount_amount и agreed_price са валидни и във валутата на курса.

- PaymentPlan има поне една вноска; сумата на вноските = agreed_price.

- Всички due_date са валидни и sequence_no е уникален.

- Ако е поискан/задължителен sales document, има достатъчни billing данни или системата блокира само document finalization, не самото записване според policy.

# **6. Команди и бизнес действия — подробна спецификация**

| **Command**              | **Actor**             | **Preconditions**                               | **Input**                                      | **Result**                               |
|--------------------------|-----------------------|-------------------------------------------------|------------------------------------------------|------------------------------------------|
| CreateParticipant        | ADMIN                 | Participant                                     | Име; optional contacts                         | Participant ACTIVE + audit               |
| CreatePayer              | ADMIN                 | Payer                                           | type + display_name; identifier когато е нужен | Payer ACTIVE + audit                     |
| CreateEnrollment         | ADMIN                 | Enrollment DRAFT                                | course + participant + payer mode              | Enrollment code + price defaults         |
| SetEnrollmentPrice       | ADMIN                 | DRAFT                                           | list snapshot/discount/agreed price            | Validated price snapshot                 |
| CreatePaymentPlan        | ADMIN                 | DRAFT                                           | plan type + schedule                           | Installments created atomically          |
| ActivateEnrollment       | ADMIN                 | DRAFT + all prerequisites                       | —                                              | ACTIVE + locked baseline                 |
| ImportBankStatement      | ADMIN/ACCOUNTANT      | Valid bank account/parser                       | File                                           | Batch + immutable transactions           |
| ConfirmPaymentAllocation | ADMIN/ACCOUNTANT      | IN BankTransaction + outstanding/credit context | transaction + enrollment/installment + amount  | Allocation + audit                       |
| ReversePaymentAllocation | ADMIN/ACCOUNTANT      | Existing active allocation                      | reason                                         | REVERSAL record                          |
| GenerateSalesDocument    | ACCOUNTANT/authorized | Requirement/request + billing data              | source event                                   | DRAFT/FINAL doc                          |
| StartCancellation        | ADMIN                 | DRAFT/ACTIVE Enrollment                         | reason                                         | Cancellation DRAFT                       |
| ApproveCancellation      | ADMIN                 | Valid settlement proposal                       | retained/refund values                         | Cancellation APPROVED + plan adjustments |
| ApproveRefund            | ADMIN/ACCOUNTANT      | Refund PLANNED                                  | destination + amount                           | APPROVED                                 |
| ReconcileRefund          | ADMIN/ACCOUNTANT      | Outgoing BankTransaction                        | transaction                                    | Refund PAID                              |
| CloseEnrollment          | ADMIN/ACCOUNTANT      | ACTIVE + no outstanding/open cases              | —                                              | CLOSED                                   |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Command handlers<br />
</strong>Всеки command handler извършва authorization → load aggregate → validate → domain mutation → dependent records → AuditEvent → commit в една DB transaction.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **7. Pricing и PaymentPlan**

## **7.1 Цена**

Course.standard_price е default, не договорената стойност. При създаване на Enrollment системата копира list_price_snapshot. Всяка отстъпка и agreed_price принадлежат на Enrollment и не се променят автоматично при бъдеща промяна на курса.

| **Поле**            | **Формула/правило**                                                                                 |
|---------------------|-----------------------------------------------------------------------------------------------------|
| list_price_snapshot | Course.standard_price в момента на enrollment draft creation или ръчно избран валиден price source. |
| discount_amount     | \>= 0 и \<= list_price_snapshot, освен изрично разрешен custom price policy.                        |
| agreed_price        | list_price_snapshot - discount_amount, освен ако има approved custom price override.                |
| currency            | = Course.currency в MVP; multi-currency conversion не се прави.                                     |

## **7.2 Plan types**

| **Тип**            | **Поведение**                                                                          |
|--------------------|----------------------------------------------------------------------------------------|
| ONE_TIME           | Една installment за целия agreed_price.                                                |
| FIXED_INSTALLMENTS | N installments; системата предлага равни суми, а последната поема rounding difference. |
| CUSTOM             | Потребителят въвежда N суми/падежи; total validation е задължителна.                   |

## **7.3 Plan immutability след activation**

След ACTIVE планът не се „редактира тихо“. Ако бизнесът изисква промяна, тя става чрез PlanRevision/explicit command с audit и ясна migration на неплатените installments. За MVP се разрешава само cancellation settlement или административна корекция от привилегирована роля.

# **8. Банков импорт и transaction normalization**

## **8.1 Import pipeline**

1\. Потребителят избира фирмена BankAccount и качва CSV/XLSX/банков export.

2\. Parser adapter идентифицира формата и създава BankImportBatch със source_checksum.

3\. Всеки ред се нормализира до BankTransaction: booking/value date, amount, currency, direction, counterparty, IBAN ако е наличен, reference/remittance, bank reference.

4\. Системата изчислява deterministic fingerprint. Existing fingerprint = duplicate → не се създава втори transaction.

5\. Batch завършва с counters: imported / duplicate / rejected / needs_review.

6\. След commit се стартира matching engine върху новите IN transactions.

| **Поле за fingerprint** | **Нормализация**                                                   |
|-------------------------|--------------------------------------------------------------------|
| bank reference          | Trim/case normalize; предпочитан stable id когато банката го дава. |
| booking date            | ISO date.                                                          |
| amount + currency       | Decimal exact, canonical sign/direction.                           |
| counterparty IBAN       | Uppercase/no spaces, когато е наличен.                             |
| remittance/reference    | Whitespace normalize; не е единствен ключ.                         |

## **8.2 Import error policy**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Никога partial silent import<br />
</strong>Невалиден ред се пази като import issue с line number/raw hash. Batch може да е COMPLETED_WITH_ERRORS, но системата не трябва да „губи“ редове без видима причина.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. Matching и PaymentAllocation engine**

<img src="assets/04/media/image3.png" style="width:6.2in;height:3.42706in" />

## **9.1 Matching hierarchy**

| **Приоритет** | **Сигнал**                                                        | **Автоматизация**                                          |
|---------------|-------------------------------------------------------------------|------------------------------------------------------------|
| 1             | Exact Enrollment.code в банковото основание и валидна сума/валута | Може AUTO_CONFIRM при еднозначен match и policy threshold. |
| 2             | Exact installment/payment reference, генериран от системата       | Може AUTO_CONFIRM.                                         |
| 3             | Known payer IBAN + еднозначен open enrollment + подходяща сума    | Suggestion; human confirm по подразбиране.                 |
| 4             | Име/наименование + сума + близък падеж                            | Suggestion only.                                           |
| 5             | Няма надежден сигнал                                              | UNMATCHED queue.                                           |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не гадаем<br />
</strong>Име на наредител не е надежден primary key. Родител, работодател или друг човек може да плати вместо курсиста. Автоматичният match трябва да е explainable и обратим.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **9.2 Allocation constraints**

- Allocation currency = BankTransaction.currency = Enrollment.currency в MVP.

- SUM(active allocations for transaction) \<= transaction absolute amount.

- INSTALLMENT allocation изисква installment да е към същия Enrollment.

- INSTALLMENT allocation не трябва да надвишава outstanding на installment, освен при explicit correction policy.

- CREDIT allocation държи излишък на enrollment-level и не маркира допълнителна installment като платена.

- Корекция се прави чрез REVERSAL, не UPDATE/DELETE на първоначалния финансов факт.

- Една DB transaction пази allocation + derived projection invalidation + AuditEvent.

## **9.3 Allocation strategy при един общ превод**

Ако reference сочи само Enrollment, а не конкретна вноска, системата предлага oldest-due-first: първо най-старото неплатено installment, после следващите, а остатъкът става CREDIT. Преди auto-confirm тази policy трябва да е включена на Company level.

# **10. Sales documents, cancellation и refunds**

## **10.1 Decision за фактура**

Process A не hard-code-ва само „invoice_requested“. DocumentRequirementResolver използва payer type, source event, Company tax configuration, LegalRuleSet и manual override с reason. За baseline: организация/юридическо лице се третира като document-required; при данъчно незадължено физическо лице фактура може да не е задължителна, но се издава при поискване.

| **Event**                                             | **Действие**                                                                              |
|-------------------------------------------------------|-------------------------------------------------------------------------------------------|
| Incoming advance payment + invoice required/requested | Create document task; source_event_id = BankTransaction/payment event.                    |
| Service completion event + balance document needed    | Create document task според LegalRuleSet.                                                 |
| Refund/correction по вече издадена фактура            | Create credit-note/correction workflow, не mutate original FINAL document.                |
| No invoice requirement                                | Няма фиктивен Word/PDF „заявка“; банката + enrollment + accounting export са източниците. |

## **10.2 Cancellation workflow**

1\. StartCancellation създава DRAFT settlement, без да променя Enrollment.status.

2\. Системата изчислява текущо paid, outstanding и open credit и показва proposal; legal/business retained amount се избира/потвърждава от оторизиран човек.

3\. ApproveCancellation записва immutable settlement snapshot, отменя бъдещите неплатени installments според settlement и изчислява refund_due.

4\. Ако refund_due \> 0, се създава Refund PLANNED.

5\. Enrollment става CANCELLED след одобрение; Cancellation става SETTLED след приключване на refund/document corrections.

## **10.3 Refund workflow**

| **Статус** | **Разрешено действие**                                                                       |
|------------|----------------------------------------------------------------------------------------------|
| PLANNED    | Проверка на основание, сума и destination.                                                   |
| APPROVED   | Може да се извърши банков превод извън системата; системата очаква outgoing BankTransaction. |
| PAID       | Има reconciled outgoing transaction; immutable completion.                                   |
| FAILED     | Опитът е неуспешен; може да се създаде нов approved attempt според policy.                   |
| CANCELLED  | Refund case е отменен преди плащане с reason.                                                |

# **11. Revenue projections и financial close**

## **11.1 Derived metrics per Enrollment**

| **Metric**       | **Definition**                                                                                     |
|------------------|----------------------------------------------------------------------------------------------------|
| gross_received   | SUM входящи allocations (INSTALLMENT + CREDIT) - reversed allocations.                             |
| refunds_paid     | SUM Refund.amount със status=PAID.                                                                 |
| net_received     | gross_received - refunds_paid.                                                                     |
| installment_paid | SUM allocations към конкретния installment - reversals.                                            |
| outstanding      | max(0, settlement_due - amount applied against obligation).                                        |
| credit_balance   | max(0, net_received - settlement_due) или explicit active CREDIT според projection implementation. |
| overdue_amount   | SUM outstanding по installments с due_date \< today.                                               |

## **11.2 CloseEnrollment prerequisites**

- Enrollment.status = ACTIVE.

- Всички активни installments са PAID или settlement ги е занулил/отменил.

- Няма unapplied incoming amount, който системата счита за unresolved.

- Няма PLANNED/APPROVED refund.

- Няма DRAFT required SalesDocument.

- Няма import/matching exception, блокиращ конкретния enrollment.

- Close command създава audit snapshot на финалните financial metrics.

# **12. Due-date engine, reminders и queues**

| **Queue / job**             | **Правило**                                                       | **Получател**    |
|-----------------------------|-------------------------------------------------------------------|------------------|
| Upcoming installments       | Due in X days; X company-configurable.                            | ADMIN            |
| Overdue installments        | due_date \< today и outstanding \> 0.                             | ADMIN            |
| Unmatched bank transactions | IN transaction без confirmed allocation след import.              | ADMIN/ACCOUNTANT |
| Partial allocations         | Transaction има свободен остатък или installment remains partial. | ADMIN/ACCOUNTANT |
| Required sales documents    | Document task approaching legal due date.                         | ACCOUNTANT       |
| Refund pending              | Approved refund без outgoing reconciliation.                      | ADMIN/ACCOUNTANT |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Reminder != state mutation<br />
</strong>Background job може да създава task/notification и да обновява derived projection, но не може сам да cancel-ва enrollment, да издава FINAL invoice или да одобрява refund.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **13. UI / екрани**

## **13.1 Navigation**

- Courses

- Participants

- Enrollments

- Payments / Bank imports

- Unmatched payments

- Sales documents

- Cancellations / Refunds

- Reports

## **13.2 Enrollment workspace — основен екран**

| **Зона**       | **Съдържание**                                                                  |
|----------------|---------------------------------------------------------------------------------|
| Header         | Enrollment code, participant, course, workflow status, payment badges.          |
| Commercial     | List price snapshot, discount, agreed price, payer.                             |
| Plan           | Installments: due date, amount, paid, outstanding, status.                      |
| Payments       | Related BankTransactions + allocations + free remainder.                        |
| Documents      | Invoice/credit note tasks and GeneratedDocuments.                               |
| Cases          | Cancellation/refund cases.                                                      |
| Audit          | Timeline на критичните действия.                                                |
| Primary action | Само следващото допустимо действие: Activate / Allocate / Close / Cancel и т.н. |

## **13.3 Bank reconciliation screen**

- Ляво: нови/unmatched BankTransaction редове.

- Дясно: ranked match suggestions с обяснение защо са предложени.

- Preview на allocation across installments преди confirm.

- Филтри: дата, сума, reference, bank account, status.

- Никога не показва „matched“ без explicit confirmed allocation или trusted auto-match policy.

## **13.4 UI rule: next-action oriented**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не показвай счетоводна сложност на оператора<br />
</strong>Основният екран трябва да отговори: колко дължи, колко е платено, какво е просрочено, има ли несъпоставен превод и кое е следващото действие. Техническите UUID, fingerprints и projection details са secondary/debug views.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **14. API contract — Process A endpoints**

| **Method** | **Endpoint**                        | **Purpose**                  |
|------------|-------------------------------------|------------------------------|
| POST       | /participants                       | Create participant           |
| GET        | /participants                       | Search/list                  |
| GET/PATCH  | /participants/{id}                  | Read/update master           |
| POST       | /payers                             | Create external payer        |
| GET/PATCH  | /payers/{id}                        | Read/update payer            |
| POST       | /enrollments                        | Create DRAFT enrollment      |
| GET        | /enrollments/{id}                   | Enrollment workspace payload |
| POST       | /enrollments/{id}/price             | Set price snapshot           |
| POST       | /enrollments/{id}/payment-plan      | Create plan                  |
| POST       | /enrollments/{id}/activate          | DRAFT→ACTIVE                 |
| POST       | /bank-imports                       | Upload/import statement      |
| GET        | /bank-transactions                  | Search/reconciliation queue  |
| GET        | /bank-transactions/{id}/suggestions | Match suggestions            |
| POST       | /bank-transactions/{id}/allocations | Confirm allocation           |
| POST       | /payment-allocations/{id}/reverse   | Create reversal              |
| POST       | /enrollments/{id}/sales-documents   | Create document task/draft   |
| POST       | /sales-documents/{id}/finalize      | Finalize document            |
| POST       | /enrollments/{id}/cancellations     | Start cancellation           |
| POST       | /cancellations/{id}/approve         | Approve settlement           |
| POST       | /refunds/{id}/approve               | Approve refund               |
| POST       | /refunds/{id}/reconcile             | Link outgoing transaction    |
| POST       | /enrollments/{id}/close             | ACTIVE→CLOSED                |

Всички command endpoints приемат Idempotency-Key за операции, които могат да бъдат повторени от UI/network retry. Error responses използват stable error codes от раздел 16.

# **15. Background jobs и system events**

| **Job/Event**               | **Trigger**                   | **Output**                                           |
|-----------------------------|-------------------------------|------------------------------------------------------|
| BankMatchJob                | След BankImportBatch commit   | Suggestions / auto allocations според policy.        |
| InstallmentStatusProjection | Allocation/reversal/date tick | Derived paid/outstanding/overdue values.             |
| DueReminderJob              | Daily                         | Tasks/notifications.                                 |
| SalesDocumentDueJob         | Payment/service event         | Document tasks + due alerts.                         |
| RefundReconciliationJob     | New outgoing transactions     | Refund match suggestions.                            |
| CourseClosureAssist         | Course completed date         | List of enrollments eligible/not eligible for close. |

## **15.1 Domain events**

- EnrollmentCreated, EnrollmentActivated, EnrollmentCancelled, EnrollmentClosed.

- PaymentPlanCreated, BankTransactionImported, PaymentAllocated, PaymentAllocationReversed.

- SalesDocumentRequired, SalesDocumentFinalized.

- RefundPlanned, RefundApproved, RefundPaid.

# **16. Validation и error catalog**

| **Code** | **Key**                        | **Meaning**                                                    |
|----------|--------------------------------|----------------------------------------------------------------|
| A001     | COURSE_NOT_OPEN                | Course does not accept enrollment.                             |
| A002     | PARTICIPANT_INACTIVE           | Participant is archived/inactive.                              |
| A003     | DUPLICATE_ENROLLMENT           | Active enrollment for same participant/course violates policy. |
| A004     | INVALID_PRICE                  | Price/discount constraints failed.                             |
| A005     | PLAN_TOTAL_MISMATCH            | Installment sum != agreed price.                               |
| A006     | INVALID_PLAN_STATE             | Attempt to mutate locked active plan.                          |
| A007     | BANK_IMPORT_DUPLICATE          | Batch checksum already imported.                               |
| A008     | BANK_TRANSACTION_DUPLICATE     | Transaction fingerprint already exists.                        |
| A009     | ALLOCATION_EXCEEDS_TRANSACTION | Allocation \> unallocated transaction amount.                  |
| A010     | INSTALLMENT_OVERALLOCATION     | Allocation \> installment outstanding.                         |
| A011     | CROSS_ENROLLMENT_ALLOCATION    | Installment does not belong to enrollment.                     |
| A012     | MISSING_BILLING_DATA           | Required sales document lacks billing data.                    |
| A013     | CANCELLATION_NOT_APPROVED      | Action requires approved settlement.                           |
| A014     | REFUND_NOT_APPROVED            | Refund cannot be reconciled before approval.                   |
| A015     | ENROLLMENT_NOT_CLOSABLE        | Open outstanding/credit/refund/document issue.                 |
| A016     | CONCURRENCY_CONFLICT           | lock_version mismatch; reload required.                        |

# **17. Security, privacy и audit requirements**

- Participant baseline не събира ЕГН. Добавяне на такъв идентификатор изисква отделно одобрено legal/security решение.

- IBAN на външен payer се пази само ако е необходим за reliable reconciliation и retention policy го позволява; банковият импорт може да държи encrypted raw data с ограничен достъп.

- Billing data за Payer се събира само когато е необходимо за документ.

- Bank import raw files не се логват в application logs; чувствителни полета се redaction/mask-ват.

- Всеки create/update/activate/allocation/reversal/cancellation/refund/final document записва actor, timestamp, before/after summary и correlation id.

- FINAL financial documents и imported BankTransaction facts са immutable.

- Access се ограничава чрез VPN + application RBAC както е дефинирано в 01.

# **18. Concurrency, idempotency и transactions**

| **Риск**                                | **Решение**                                                                    |
|-----------------------------------------|--------------------------------------------------------------------------------|
| Двама потребители редактират enrollment | Optimistic lock_version; stale update → 409 CONCURRENCY_CONFLICT.              |
| Double click Activate                   | Idempotency-Key + current-state guard.                                         |
| Същият банков файл се качва два пъти    | BankImportBatch.source_checksum UNIQUE.                                        |
| Същият банков ред идва в нов файл       | BankTransaction fingerprint UNIQUE.                                            |
| Двама allocation-ват една транзакция    | SELECT/lock or serializable financial allocation transaction + sum constraint. |
| Network retry на allocation             | Idempotency-Key; връща същия result.                                           |
| Refund reconcile повторен               | Refund + BankTransaction unique business guard.                                |
| Partial failure при command             | State change + dependent records + AuditEvent в една DB transaction.           |

# **19. Acceptance tests — минимален набор преди production**

| **ID** | **Scenario**                             | **Expected**                                                               |
|--------|------------------------------------------|----------------------------------------------------------------------------|
| A-T01  | Create/activate one-time enrollment      | DRAFT → ACTIVE; 1 installment = agreed_price.                              |
| A-T02  | Create 4-installment plan                | Sum exactly matches agreed_price; unique sequence.                         |
| A-T03  | Reject bad plan                          | Activation blocked when installment sum mismatches.                        |
| A-T04  | Split payment                            | One installment paid by 2 BankTransactions.                                |
| A-T05  | One transfer covers 2 installments       | Allocation engine splits correctly.                                        |
| A-T06  | Overpayment                              | Excess becomes CREDIT/unapplied enrollment amount, not hidden.             |
| A-T07  | Duplicate bank import                    | Second upload creates 0 duplicate transactions.                            |
| A-T08  | Duplicate transaction in different batch | Fingerprint prevents duplicate fact.                                       |
| A-T09  | Exact enrollment code matching           | Suggestion/auto-match is deterministic and explainable.                    |
| A-T10  | Wrong-name payer                         | Payment can still match through reference; no participant-name dependency. |
| A-T11  | Reverse allocation                       | Original remains; REVERSAL restores outstanding correctly.                 |
| A-T12  | Overdue projection                       | Past due partial installment shows overdue amount.                         |
| A-T13  | Invoice requirement                      | Organization/requested invoice creates document task.                      |
| A-T14  | Cancellation with refund                 | Approved settlement creates planned refund and cancels future obligations. |
| A-T15  | Refund reconciliation                    | Outgoing transaction moves refund to PAID.                                 |
| A-T16  | Close blocked                            | Open installment/refund/doc issue blocks close.                            |
| A-T17  | Close success                            | Fully settled enrollment closes with immutable audit snapshot.             |
| A-T18  | RBAC                                     | Unauthorized user cannot finalize document/refund.                         |
| A-T19  | Concurrency                              | Stale lock version rejected without overwriting.                           |
| A-T20  | Audit                                    | Every critical command has one correlated AuditEvent.                      |

# **20. Implementation order — vertical slices**

1\. Participant + Payer CRUD + duplicate suggestions.

2\. Enrollment DRAFT + price snapshot + activation validation.

3\. PaymentPlan/Installment engine + derived plan views.

4\. BankAccount + BankImportBatch + first parser adapter + idempotent BankTransaction.

5\. Bank reconciliation UI + manual PaymentAllocation.

6\. Automatic match suggestions + oldest-due-first preview.

7\. Allocation reversal + projections for paid/outstanding/overdue/credit.

8\. SalesDocument requirement/task + template generation integration.

9\. Cancellation settlement + Refund workflow.

10\. Financial close + Process C export hooks.

11\. Background reminders, hardening, security tests and performance indexes.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Първа работеща vertical slice<br />
</strong>Course → Participant → Enrollment → ONE_TIME plan → import една банковa транзакция → allocation → derived PAID → close. Това проверява целия stack и финансовия модел преди да добавим installments, invoices и refunds.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **21. Legal/compliance reference snapshot — 23.09.2026**

Този раздел е reference за дизайна, не заместител на бъдещия LEGAL_RULES документ или счетоводна/правна проверка. Производствените правила за документи, срокове и данъчно третиране трябва да са versioned configuration и да бъдат потвърдени преди activation.

| **Източник**          | **Какво потвърждава за дизайна**                                                                                                                                                                                                                                | **Официален URL**                                                                                                            |
|-----------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------|
| НАП — Фактуриране     | Правилата за фактуриране се прилагат и за нерегистрирани по ЗДДС доставчици; фактура може да не се издава при получател данъчно незадължено физическо лице, но се издава при желание на страна. Общият срок е до 5 дни от данъчното събитие/авансовото плащане. | https://nra.bg/wps/portal/nra/taxes/dds-v-balgariya/fakturirane/fakturirane                                                  |
| НАП — Наредба Н-18    | При плащане чрез внасяне по платежна сметка, кредитен превод или директен дебит общото правило освобождава от издаване на фискален бон; payment-method classification трябва да е rule-driven.                                                                  | https://nra.bg/wps/wcm/connect/nra.bg25863/6e2bcfb7-8035-445d-901f-e7f49a3d772e/Naredba_H-18_26022021.pdf                    |
| НАП — сторно операции | При възстановяване по банков път не възниква автоматично задължение за сторно фискален бон по описаните правила; при вече издадена фактура може да е нужен credit-note/correction workflow.                                                                     | https://nra.bg/wps/portal/nra/fiskalni-ustroystva-supto-i-e-magazini/dokumenti-zaprodajba-i-storno-operatsii/Storno-operacii |

# **22. Отворени решения за v0.2**

| **Тема**                               | **Baseline v0.1**                            | **Решение за следваща версия**                                 |
|----------------------------------------|----------------------------------------------|----------------------------------------------------------------|
| Public registration form               | Не е част от private VPN app.                | Отделен public intake service/API, ако е нужен.                |
| Card/POS payments                      | Извън baseline.                              | Добавяне на payment-method adapters + фискални правила.        |
| Multiple currencies                    | Една валута на Enrollment.                   | FX snapshot/domain model при реална нужда.                     |
| Installment plan revision after ACTIVE | Само explicit admin correction/cancellation. | PlanRevision entity при доказана нужда.                        |
| Automatic bank API                     | File import first.                           | Open banking/API connector след стабилен reconciliation model. |
| Invoice numbering/tax fields           | SalesDocument shell е дефиниран.             | DOCUMENTS + LEGAL_RULES спецификация.                          |
| Refund policy                          | Human-approved settlement.                   | Configurable business/legal policy matrix.                     |
| Retention/anonymization                | Не е фиксиран срок.                          | Security/Legal spec.                                           |

# **23. Definition of Process A complete**

Process A се счита за функционално завършен за MVP, когато стандартен курсист може да бъде записан веднъж, да получи произволен валиден план на вноски, реалните банкови преводи да се импортират без дублиране и да се разпределят проследимо към задълженията, системата да изчислява paid/outstanding/overdue без ръчно въвеждане, нужните продажбени документи да се задействат по rule-based logic, cancellation/refund да са контролирани и audit-нати, а enrollment да може да се приключи само при чисто финансово състояние.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Следващ документ<br />
</strong>05 — PROCESS C: Фирмени отчети и счетоводни експорти. След него се фиксират cross-cutting спецификациите: API, Database Schema, Security, Documents, Legal Rules и Test Plan.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>
