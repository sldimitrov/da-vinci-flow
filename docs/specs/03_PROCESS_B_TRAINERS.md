**03 — PROCESS B**

**Обучители, договори, хонорари и отчетност**

Програмистка спецификация • v0.1

| **Параметър**          | **Стойност**                                                                              |
|------------------------|-------------------------------------------------------------------------------------------|
| Версия                 | 0.1                                                                                       |
| Статус                 | Baseline за имплементация на Process B                                                    |
| Дата                   | 23.09.2026                                                                                |
| Родителски документ    | 01 — Архитектура и концепция v0.1                                                         |
| Domain model           | 02 — DOMAIN MODEL v0.1                                                                    |
| Основен aggregate root | TrainerAssignment                                                                         |
| MVP модел              | Един общ хонорар, едно приемане, едно логическо плащане след курса                        |
| Следващи документи     | 04 — Process A; 05 — Process C; след това API/DB/Security/Documents/Legal Rules/Test Plan |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Ключова цел<br />
</strong>Да се превърне административният процес с обучителя в детерминиран workflow, който минимизира ръчното въвеждане, пази правни/финансови snapshots и генерира документи, калкулации и compliance payload-и от един източник на истина.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, граници и принципи**

Process B управлява пълния административен жизнен цикъл на обучител, възложен към конкретен курс: договориране, декларирани осигурителни/данъчни факти, приключване и приемане на работата, калкулация, еднократно плащане, периодична отчетност и годишно включване в справката по чл. 73 ЗДДФЛ.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не е счетоводен ERP<br />
</strong>Системата подготвя доказуеми данни, документи, изчисления и декларационни payload-и. В MVP не води главна книга, не осчетоводява сметки и не заменя професионалния счетоводен софтуер.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **1.1 В обхвата**

- Мастер профил на обучител без login.

- Възлагане TrainerAssignment за конкретен Course.

- Версиониран граждански договор и анекси/нови версии.

- Версионирана декларация за осигурителен статус по всеки месец на услугата.

- Отделни данъчни декларации/избори, когато влияят върху удържането.

- Еднократно приемане на 4-месечната (или друга) работа в края на периода.

- Версионирана калкулация по LegalRuleSet.

- Сметка за изплатени суми/друг приложим документ по правилата.

- Един логически TrainerPayout и reconciliation към изходяща банковa транзакция.

- D1/D6/чл.55 и годишна чл.73 като ComplianceBatch + items.

- Документен versioning, audit, permissions, idempotency и immutable snapshots.

## **1.2 Извън обхвата**

- Присъствия, учебни материали, задачи, LMS и педагогически контрол.

- Портал/login за обучителя в MVP.

- Аванси и частични плащания на хонорара; baseline е едно плащане след приемане.

- Автоматично банково нареждане без човешко одобрение.

- Автоматично подаване към НАП без финално счетоводно/човешко потвърждение.

- Пълно годишно корпоративно приключване на ЕООД.

## **1.3 Непроменими архитектурни принципи**

| **ID**   | **Принцип**             | **Изискване**                                                                                          |
|----------|-------------------------|--------------------------------------------------------------------------------------------------------|
| B-INV-01 | Data first              | Правните и финансовите факти се пазят в DB; документите са output.                                     |
| B-INV-02 | Workflow only           | TrainerAssignment.status се променя само чрез домейн команда.                                          |
| B-INV-03 | No retroactive mutation | Подписани договори, одобрени калкулации, финални документи и платени операции не се редактират назад.  |
| B-INV-04 | Versioned legal rules   | Ставки, лимити, срокове и алгоритми идват от LegalRuleSet/Legal Rules spec, не от UI constants.        |
| B-INV-05 | One payment baseline    | Един одобрен calculation → максимум един TrainerPayout.                                                |
| B-INV-06 | Traceability            | Всяка критична команда създава AuditEvent в същата транзакция.                                         |
| B-INV-07 | PII minimization        | ЕГН/ЛНЧ и IBAN се маскират в UI/logs и се пазят криптирано.                                            |
| B-INV-08 | Human approval          | Приемане, approval на calculation, payout approval и compliance submission са човешки контролни точки. |

# **2. Актьори, роли и разделение на отговорностите**

| **Действие**                                | **ADMIN**          | **ACCOUNTANT**     | **SYSTEM**                     |
|---------------------------------------------|--------------------|--------------------|--------------------------------|
| Създава/редактира Trainer master            | Да                 | Преглед            | —                              |
| Създава TrainerAssignment                   | Да                 | Преглед            | —                              |
| Подготвя договор                            | Да                 | Преглед            | Генерира документ              |
| Маркира договор като подписан               | Да                 | Преглед            | Валидира                       |
| Въвежда/потвърждава декларация на обучителя | Да                 | Да                 | Предгенерира месеците          |
| Маркира работата COMPLETED                  | Да                 | Преглед            | Напомня                        |
| Финализира приемането                       | Да                 | Не по подразбиране | Генерира протокол              |
| Изчислява хонорара                          | Инициира           | Да                 | Calculation engine             |
| Одобрява калкулацията                       | Не по подразбиране | Да                 | Заключва snapshot              |
| Одобрява payout                             | Да                 | Може да подготви   | Генерира платежни данни        |
| Reconcile банков превод                     | Да                 | Да                 | Автоматично предложение/импорт |
| Подготвя D1/D6/чл.55/чл.73                  | Преглед            | Да                 | Batch engine                   |
| Маркира submission/acceptance от НАП        | Преглед            | Да                 | Пази refs/status               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Separation of duties<br />
</strong>Малка фирма може да даде и двете роли на един User, но системата трябва да пази кой е изпълнил всяка контролна стъпка. Не се разрешава „SYSTEM“ да симулира човешко одобрение.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Process B — общ поток и state machine**

TrainerAssignment е workflow root. Contract, декларации, acceptance, calculation и payout са зависими/versioned обекти, свързани с конкретното възлагане.

<img src="assets/03/media/image1.png" style="width:6.8in;height:0.8921in" />

## **3.1 Значение на статусите**

| **Статус**        | **Смисъл**                                                                                 | **Минимален критерий за влизане**                          |
|-------------------|--------------------------------------------------------------------------------------------|------------------------------------------------------------|
| DRAFT             | Възлагането е създадено, но още не е договорено.                                           | Trainer + Course + service period.                         |
| CONTRACT_READY    | Има валиден draft договор, готов за подписване.                                            | Пълни master данни + contract validation.                  |
| CONTRACTED        | Има подписана и заключена текуща договорна версия.                                         | SIGNED TrainerContract.                                    |
| ACTIVE            | Услугата е започнала.                                                                      | CONTRACTED + service_start_date reached/explicit activate. |
| COMPLETED         | Администраторът потвърждава, че договореният период/работа е приключил.                    | ACTIVE + completion command.                               |
| ACCEPTED          | Работата е приета с финализиран Acceptance.                                                | COMPLETED + ACCEPTED/ACCEPTED_WITH_REMARKS.                |
| CALCULATED        | Има APPROVED FeeCalculation.                                                               | ACCEPTED + confirmed declarations + LegalRuleSet.          |
| READY_FOR_PAYMENT | Има одобрен TrainerPayout, готов за банково плащане.                                       | APPROVED calculation + payout approval.                    |
| PAID              | Реален изходящ банков превод е reconciled към payout.                                      | MATCHED OUT BankTransaction.                               |
| REPORTED          | Всички задължителни периодични и годишни compliance елементи са приети или NOT_APPLICABLE. | PAID + compliance completion guard.                        |
| CANCELLED         | Възлагането е прекратено без baseline payout.                                              | Само разрешени ранни състояния в MVP.                      |

## **3.2 Разрешени преходи**

| **От**                          | **Команда**        | **Към**           | **Основни guards**                                      |
|---------------------------------|--------------------|-------------------|---------------------------------------------------------|
| —                               | CreateAssignment   | DRAFT             | Trainer ACTIVE, Course not CANCELLED/ARCHIVED.          |
| DRAFT                           | PrepareContract    | CONTRACT_READY    | Валидни master данни; draft contract passes validation. |
| CONTRACT_READY                  | SignContract       | CONTRACTED        | SIGNED snapshot + final document/hash.                  |
| CONTRACTED                      | ActivateAssignment | ACTIVE            | start date reached; no pending invalid contract.        |
| ACTIVE                          | CompleteAssignment | COMPLETED         | Explicit admin confirmation; no automatic acceptance.   |
| COMPLETED                       | FinalizeAcceptance | ACCEPTED          | Acceptance ACCEPTED or ACCEPTED_WITH_REMARKS.           |
| ACCEPTED                        | ApproveCalculation | CALCULATED        | Approved calculation + current inputs frozen.           |
| CALCULATED                      | ApprovePayout      | READY_FOR_PAYMENT | No unresolved calc/document blockers.                   |
| READY_FOR_PAYMENT               | ReconcilePayout    | PAID              | Matching OUT BankTransaction amount/currency.           |
| PAID                            | CloseReported      | REPORTED          | All required compliance obligations completed.          |
| DRAFT/CONTRACT_READY/CONTRACTED | CancelAssignment   | CANCELLED         | Before service start; reason required.                  |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No silent transitions<br />
</strong>Датата сама по себе си не сменя правен/финансов статус. Background job може да създава reminder или „eligible for activation/completion“, но юридически значимият преход е команда с actor и audit.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **4. Domain delta спрямо 02 — DOMAIN MODEL**

Process B уточнява два факта, които не трябва да се смесват с InsuranceDeclaration: данъчен статус/декларации на получателя и избор за удържане през IV тримесечие. Затова v0.1 предлага допълнителен versioned entity TrainerTaxInstruction.

## **4.1 Нов entity: TrainerTaxInstruction**

| **Поле**                 | **Тип** | **Задълж.** | **Правило**                                                                         |
|--------------------------|---------|-------------|-------------------------------------------------------------------------------------|
| id                       | UUID    | Да          | PK.                                                                                 |
| assignment_id            | UUID FK | Да          | Към TrainerAssignment.                                                              |
| version_no               | int     | Да          | Версия.                                                                             |
| status                   | enum    | Да          | DRAFT / CONFIRMED / SUPERSEDED.                                                     |
| self_insured_declared    | bool    | Да          | Писмено заявено обстоятелство, което влияе върху withholding workflow.              |
| q4_withholding_requested | bool    | Да          | Има значение само ако payment date попада в IV тримесечие и rule set допуска избор. |
| declared_at              | date    | Не          | Задължително при CONFIRMED.                                                         |
| source_document_id       | UUID FK | Не          | Сканирана/генерирана декларация при нужда.                                          |
| notes                    | text    | Не          | Кратки административни бележки без чувствителни данни.                              |

## **4.2 Допълнение към InsuranceMonthStatus**

| **Поле**                   | **Тип**       | **Причина**                                                     |
|----------------------------|---------------|-----------------------------------------------------------------|
| pensioner                  | bool nullable | При някои категории осигуряването е по избор/специално правило. |
| pensioner_insurance_opt_in | bool nullable | Пази деклариран избор, когато е приложим.                       |
| other_income_known         | bool          | Разграничава „0“ от „не е известно/не е предоставено“.          |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Migration note<br />
</strong>Тези полета/entity трябва да бъдат добавени към 02 Domain Model при v0.2. До тогава Process B е authoritative за тази разлика.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **5. Данни и prerequisites преди договориране**

## **5.1 Trainer master — minimum completeness**

| **Поле**            | **Изискване преди CONTRACT_READY**                      | **UI поведение**                                            |
|---------------------|---------------------------------------------------------|-------------------------------------------------------------|
| Име                 | Задължително                                            | Показва се в пълен вид само на users с подходящ permission. |
| Personal identifier | Задължително                                            | Encrypted + masked; duplicate detection по fingerprint.     |
| Адрес               | Задължително                                            | Използва се за договорен snapshot.                          |
| IBAN                | Задължително преди payout; препоръчително преди договор | Masked в UI; пълната стойност никога в logs.                |
| Email/phone         | Незадължително                                          | Административен контакт.                                    |
| Trainer.status      | ACTIVE                                                  | INACTIVE/ARCHIVED не може да получи ново assignment.        |

## **5.2 TrainerAssignment — baseline**

Възлагането съдържа service_start_date/service_end_date, но не дублира gross fee. Договореният хонорар е authoritative в текущия SIGNED TrainerContract snapshot.

# **6. Команди и бизнес действия — подробна спецификация**

| **Команда**                          | **Роля**         | **API**                                                      | **Preconditions**                                                                                       | **Writes/side effects**                                                                      | **Ключови грешки**                                          |
|--------------------------------------|------------------|--------------------------------------------------------------|---------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------|-------------------------------------------------------------|
| B-CMD-01 CreateTrainer               | ADMIN            | POST /trainers                                               | Няма duplicate fingerprint.                                                                             | Trainer ACTIVE + audit CREATE.                                                               | 409 TRAINER_DUPLICATE; 422 VALIDATION_ERROR                 |
| B-CMD-02 UpdateTrainer               | ADMIN            | PATCH /trainers/{id}                                         | Trainer exists; optimistic lock.                                                                        | Mutable master data updated + masked audit.                                                  | 409 VERSION_CONFLICT; 422 INVALID_IBAN                      |
| B-CMD-03 CreateAssignment            | ADMIN            | POST /trainer-assignments                                    | Trainer ACTIVE; Course valid; dates valid.                                                              | Assignment DRAFT + code TAS-... + audit.                                                     | 409 DUPLICATE_ACTIVE_ASSIGNMENT if same logical assignment. |
| B-CMD-04 PrepareContract             | ADMIN            | POST /trainer-assignments/{id}/contracts                     | Assignment DRAFT/CONTRACT_READY.                                                                        | New DRAFT contract version; validate; assignment CONTRACT_READY when complete.               | 422 CONTRACT_INPUT_INCOMPLETE                               |
| B-CMD-05 SignContract                | ADMIN            | POST /contracts/{id}/sign                                    | Contract DRAFT; assignment CONTRACT_READY; generated final file present or signature evidence supplied. | Contract SIGNED+locked; prior signed version superseded if amendment; assignment CONTRACTED. | 409 CONTRACT_VERSION_CONFLICT                               |
| B-CMD-06 ConfirmInsuranceDeclaration | ADMIN/ACCOUNTANT | POST /assignments/{id}/insurance-declarations/{decl}/confirm | Rows exactly cover service months; mandatory facts provided.                                            | Declaration CONFIRMED; prior current version SUPERSEDED.                                     | 422 MONTH_COVERAGE_INVALID                                  |
| B-CMD-07 ConfirmTaxInstruction       | ADMIN/ACCOUNTANT | POST /assignments/{id}/tax-instructions/{x}/confirm          | Declaration complete.                                                                                   | Instruction CONFIRMED; prior version SUPERSEDED.                                             | 422 TAX_INSTRUCTION_INVALID                                 |
| B-CMD-08 ActivateAssignment          | ADMIN            | POST /assignments/{id}/activate                              | CONTRACTED; start date reached; no cancelled contract.                                                  | status ACTIVE.                                                                               | 409 INVALID_STATE                                           |
| B-CMD-09 CompleteAssignment          | ADMIN            | POST /assignments/{id}/complete                              | ACTIVE.                                                                                                 | status COMPLETED; completed_at set.                                                          | 409 INVALID_STATE                                           |
| B-CMD-10 FinalizeAcceptance          | ADMIN            | POST /assignments/{id}/acceptance/finalize                   | COMPLETED; acceptance draft exists.                                                                     | Acceptance locked; protocol FINAL; assignment ACCEPTED.                                      | 422 ACCEPTANCE_DATE_REQUIRED                                |
| B-CMD-11 CalculateFee                | ACCOUNTANT       | POST /assignments/{id}/calculations                          | ACCEPTED; current SIGNED contract + CONFIRMED declarations + applicable LegalRuleSet.                   | Creates DRAFT FeeCalculation snapshot; no state change.                                      | 422 MISSING_LEGAL_INPUT                                     |
| B-CMD-12 ApproveCalculation          | ACCOUNTANT       | POST /calculations/{id}/approve                              | DRAFT calc passes deterministic re-validation.                                                          | APPROVED+locked; assignment CALCULATED.                                                      | 409 INPUTS_CHANGED_RECALCULATE                              |
| B-CMD-13 ApprovePayout               | ADMIN            | POST /assignments/{id}/payout/approve                        | CALCULATED; current approved calc; payout IBAN snapshot; required payment docs.                         | TrainerPayout APPROVED; assignment READY_FOR_PAYMENT.                                        | 422 PAYOUT_BLOCKED                                          |
| B-CMD-14 ReconcilePayout             | ADMIN/ACCOUNTANT | POST /payouts/{id}/reconcile                                 | READY_FOR_PAYMENT; OUT transaction available.                                                           | Payout PAID + bank_transaction_id; assignment PAID.                                          | 409 AMOUNT_OR_CURRENCY_MISMATCH                             |
| B-CMD-15 BuildCompliance             | ACCOUNTANT       | POST /compliance/build?source=payout\|period                 | Eligible approved/paid facts.                                                                           | Idempotently creates/updates DRAFT batches/items.                                            | 409 BATCH_ALREADY_FINAL                                     |
| B-CMD-16 MarkSubmitted               | ACCOUNTANT       | POST /compliance/{id}/submit-record                          | READY batch + external submission performed.                                                            | status SUBMITTED + ref.                                                                      | 422 EXTERNAL_REFERENCE_REQUIRED                             |
| B-CMD-17 MarkAccepted/Rejected       | ACCOUNTANT       | POST /compliance/{id}/result                                 | SUBMITTED.                                                                                              | ACCEPTED or REJECTED + response summary.                                                     | 409 INVALID_STATE                                           |
| B-CMD-18 CloseReported               | ACCOUNTANT       | POST /assignments/{id}/close-reported                        | PAID + compliance matrix all completed/not applicable.                                                  | assignment REPORTED.                                                                         | 409 COMPLIANCE_INCOMPLETE                                   |

# **7. Договорен workflow и версии**

## **7.1 Създаване на договор**

1.  ADMIN създава TrainerAssignment DRAFT.

2.  Системата предлага service period от Course, но позволява ограничена корекция.

3.  ADMIN въвежда gross_fee, currency, payment_due_days и допълнителни договорни параметри.

4.  Backend валидира и създава TrainerContract DRAFT version 1.

5.  Document service генерира DOCX/PDF от versioned template и текущите snapshots.

6.  Когато договорът е готов, assignment става CONTRACT_READY.

7.  След реално подписване ADMIN изпълнява SignContract; contract се заключва и assignment става CONTRACTED.

## **7.2 Анекс/нова договорна версия**

Подписан договор никога не се edit-ва. Промяна на сума, срок или съществено условие създава нов TrainerContract version с supersedes_contract_id. След подписване новата версия става текуща; старата остава доказуемо SIGNED/SUPERSEDED. Ако вече има APPROVED FeeCalculation, договорна промяна е блокирана за baseline и изисква отделен correction workflow.

## **7.3 Cancellation**

MVP разрешава CancelAssignment само преди фактическо започване на услугата. Ако има SIGNED договор, системата изисква reason и може да генерира документ за прекратяване. След ACTIVE cancellation/partial remuneration е извън baseline и трябва да се добави като отделен change request.

# **8. Осигурителна и данъчна декларация на обучителя**

## **8.1 Автоматично генериране на service months**

При създаване на InsuranceDeclaration системата генерира един InsuranceMonthStatus за всеки календарен месец, който се пресича със service_start_date–service_end_date. Потребителят не създава редовете ръчно.

| **Start**  | **End**    | **Generated months**               |
|------------|------------|------------------------------------|
| 2026-10-15 | 2027-01-20 | 2026-10, 2026-11, 2026-12, 2027-01 |
| 2026-01-01 | 2026-04-30 | 2026-01, 2026-02, 2026-03, 2026-04 |

## **8.2 Required month facts**

| **Факт**                    | **Валидация**             | **Използване**                                                                           |
|-----------------------------|---------------------------|------------------------------------------------------------------------------------------|
| insured_on_other_ground     | bool required             | Определя дали размерът на месечното възнаграждение влияе на задължението за осигуряване. |
| other_income_known          | bool required             | Предпазва от приемане на NULL като 0.                                                    |
| other_insurable_income      | amount conditional        | Използва се за максималния месечен осигурителен доход и поредността на доходите.         |
| max_income_declared_reached | bool nullable             | Shortcut факт, когато обучителят декларира достигане на максимума.                       |
| self_insured                | bool nullable/conditional | Ако е декларирано самоосигуряване, payer contribution/tax workflow може да е различен.   |
| pensioner                   | bool nullable             | Активира правила за пенсионер.                                                           |
| pensioner_insurance_opt_in  | bool conditional          | Задължително, ако pensioner и rule set го изисква.                                       |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No guessing<br />
</strong>Системата никога не попълва „осигурен другаде = не“, „друг доход = 0“ или „самоосигуряващ се = не“ по подразбиране. Липсващ факт е blocker за APPROVED calculation, освен ако LegalRuleSet изрично допуска inference.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. Calculation Engine — функционална спецификация**

## **9.1 Inputs**

| **Източник**          | **Вход**                                                                                                   |
|-----------------------|------------------------------------------------------------------------------------------------------------|
| TrainerContract       | gross_fee, currency, service period/payment terms snapshot.                                                |
| InsuranceDeclaration  | confirmed person/month facts.                                                                              |
| TrainerTaxInstruction | self-insured declaration and Q4 election.                                                                  |
| LegalRuleSet          | recognized expense rate, contribution rates, min/max thresholds, health/social rules, rounding, deadlines. |
| Planned payment date  | Квартал/година за withholding logic.                                                                       |
| System date           | Само за eligibility/reminders; не за промяна на исторически резултат.                                      |

## **9.2 Baseline calculation pipeline**

8.  Определи броя на service months и активния LegalRuleSet за всеки месец/релевантна дата.

9.  Вземи gross_amount от текущия SIGNED contract snapshot.

10. Изчисли recognized expenses по rule set. За стандартен доход по извънтрудово правоотношение процентът е параметър, а не hard-coded UI стойност.

11. Разпредели дохода след нормативните разходи по service months чрез versioned allocation policy. Baseline policy е equal-by-service-month, когато договорът е за един общ резултат за повече от един месец; конкретното legal rule се конфигурира и тества.

12. За всеки месец определи payer insurance applicability според self-insured/pensioner/other-ground facts и минималния праг.

13. Приложи поредността на други осигурителни доходи и максималния месечен осигурителен доход; гражданският доход не може да вдига сбора над максимума.

14. Изчисли лични и работодателски осигурителни/здравни вноски по компонент и месец.

15. Изчисли taxable base и withholding logic. Ако получателят валидно е декларирал самоосигуряване, payer tax workflow следва rule set. Ако плащането е в IV тримесечие, withholding се извършва само при приложимото писмено искане.

16. Изчисли net_amount и employer_total_cost.

17. Запиши всички inputs, component results, rule versions и rounding steps в details_snapshot.

18. При approval заключи calculation. Никаква бъдеща промяна в Trainer master или LegalRuleSet не променя историческия snapshot.

## **9.3 Rounding**

Rounding policy е част от LegalRuleSet и се прилага по най-ниското ниво, изисквано от съответния официален формат. Calculation engine не използва binary floating-point. Всички monetary операции са decimal/NUMERIC.

## **9.4 Calculation revision**

Ако преди payout се установи грешка, APPROVED calculation не се edit-ва. Създава се version N+1; предходната става SUPERSEDED след approval на новата. Ако payout вече е PAID, корекцията е извън baseline и изисква отделен correction/recovery workflow.

# **10. Acceptance, документи и payout**

## **10.1 Acceptance**

| **Стъпка**   | **Поведение**                                                                                              |
|--------------|------------------------------------------------------------------------------------------------------------|
| Create draft | След COMPLETED системата създава Acceptance DRAFT v1.                                                      |
| Finalize     | ADMIN избира ACCEPTED / ACCEPTED_WITH_REMARKS / REJECTED.                                                  |
| Accepted     | acceptance_date + accepted_by mandatory; протоколът се генерира и FINAL-ва.                                |
| Rejected     | Assignment не преминава ACCEPTED; calculation е забранена.                                                 |
| Correction   | Нова version; старата SUPERSEDED. След APPROVED calculation correction е блокирана без специален workflow. |

## **10.2 Документна матрица**

| **Документ**                      | **Trigger**                                    | **Source of truth**                         | **MVP output**                           |
|-----------------------------------|------------------------------------------------|---------------------------------------------|------------------------------------------|
| Граждански договор                | Prepare/Sign contract                          | Trainer + Course + TrainerContract snapshot | DOCX/PDF, versioned.                     |
| Декларация за осигурителен статус | Insurance declaration                          | InsuranceDeclaration + months               | PDF/DOCX; вътрешен образец.              |
| Данъчна инструкция/IV тримесечие  | Tax instruction when applicable                | TrainerTaxInstruction                       | PDF/DOCX; вътрешен образец.              |
| Приемо-предавателен протокол      | FinalizeAcceptance                             | Acceptance + contract/assignment snapshots  | PDF/DOCX FINAL.                          |
| Сметка за изплатени суми          | Calculation/payout eligibility when applicable | FeeCalculation + official exporter/template | Официален формат/образец.                |
| Служебна бележка                  | При поискване                                  | Year-to-date paid data                      | Официален формат; request-driven.        |
| Compliance exports                | Batch READY                                    | ComplianceBatch + items                     | XML/CSV/other official versioned format. |

## **10.3 Payout**

19. След APPROVED calculation backend създава TrainerPayout PLANNED с amount = net_amount и snapshot на текущия Trainer payout IBAN.

20. ADMIN/ACCOUNTANT преглежда destination last4, amount, due_date и blockers.

21. ADMIN изпълнява ApprovePayout → APPROVED и assignment READY_FOR_PAYMENT.

22. Самото банково нареждане остава извън приложението в MVP или се подготвя като export без автоматично изпращане.

23. След импорт на банковото извлечение системата предлага match по amount/currency/date/reference/IBAN last4.

24. Човек потвърждава reconciliation, освен при бъдеща изрично разрешена high-confidence automation.

25. При match payout става PAID и assignment PAID. BankTransaction остава immutable external fact.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No partial payout in MVP<br />
</strong>Ако банковата транзакция е за по-малка или по-голяма сума от одобрения payout, автоматично PAID е забранено. Частични/разделени плащания се проектират отделно.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **11. Compliance — D1, D6, чл. 55 и чл. 73**

<img src="assets/03/media/image2.png" style="width:6.8in;height:3.24937in" />

## **11.1 Общ модел**

ComplianceBatch е фирмен контейнер за конкретен вид и период. Process B не създава „една декларация на обучителя“, а логически items, които могат да бъдат person-month или aggregate и се събират в batch според официалния формат.

## **11.2 D1 — logical payload**

| **Поле/група**                    | **Източник**                                   | **Правило**                                                                                          |
|-----------------------------------|------------------------------------------------|------------------------------------------------------------------------------------------------------|
| trainer_id / personal identity    | Trainer encrypted identity                     | Подаване само чрез exporter; plaintext не се записва в audit.                                        |
| period_month                      | Calculation.details_snapshot month             | Един item за всеки релевантен месец, когато rule engine определя, че D1 е приложима.                 |
| insured_type                      | LegalRuleSet/export schema                     | Baseline за работа без трудово правоотношение използва съответния официален код; exporter versioned. |
| insured days/income/contributions | Calculation month breakdown                    | Никога не се въвеждат втори път ръчно.                                                               |
| payment month/date metadata       | TrainerPayout/BankTransaction + exporter rules | Срокът/декларационната дата се определят от правилата за възнаграждението.                           |

## **11.3 D6 — aggregate payload**

D6 не е 1:1 с TrainerAssignment. Batch engine агрегира дължимите вноски за фирмата по изисквания официален период/вид плащане от всички eligible FeeCalculations. Връзката до конкретните calculations се пази чрез ComplianceBatchItem за traceability.

## **11.4 Чл. 55**

Art.55 batch се създава за тримесечието на удържания авансов данък. Ако няма payer-withheld tax за даден payout, той не създава amount в batch. При IV тримесечие rule engine проверява CONFIRMED TrainerTaxInstruction за писмен избор, преди да включи withholding.

## **11.5 Чл. 73**

Годишният ART73 batch се генерира от реално изплатените през годината доходи и свързаните удържани данъци/задължителни осигурителни вноски. Един обучител може да има много assignments/payouts, но exporter ги агрегира/представя според официалната годишна schema и запазва traceability до източниците.

## **11.6 Compliance statuses**

| **Status** | **Смисъл**                                | **Разрешени действия**                                |
|------------|-------------------------------------------|-------------------------------------------------------|
| DRAFT      | Събран payload, може да се rebuild-ва.    | Rebuild/validate/delete draft.                        |
| READY      | Валидиран и заключен payload за подаване. | Generate export; mark submitted.                      |
| SUBMITTED  | Подадено външно.                          | Record result.                                        |
| ACCEPTED   | Прието от институцията.                   | Immutable; correction = new corrective batch/version. |
| REJECTED   | Отхвърлено.                               | Create corrected draft preserving history.            |
| CANCELLED  | Няма да се подава.                        | Reason required; only before accepted.                |

# **12. Due-date engine и reminders**

Сроковете не са hard-coded в UI. LegalRuleSet/Legal Rules service връща due dates въз основа на payment date, report type и календар (включително неработен ден, когато официалното правило го изисква).

| **Reminder**                     | **Default behavior**                            | **Escalation**                                      |
|----------------------------------|-------------------------------------------------|-----------------------------------------------------|
| Contract not signed before start | 7 дни и 1 ден преди service_start_date.         | Dashboard blocker; activation disabled.             |
| Missing confirmed declaration    | 7 дни преди planned completion + при COMPLETED. | Calculation blocked.                                |
| Acceptance pending               | На service_end_date/after completion.           | Calculation blocked.                                |
| Payout due                       | N дни преди due_date според contract.           | Overdue badge; no silent auto-pay.                  |
| D1/D6 due                        | Generated from payout/payment month rules.      | Daily until batch ACCEPTED.                         |
| Art.55 due                       | Quarter-based.                                  | Daily in configurable window.                       |
| Art.73 due                       | Annual.                                         | Dashboard + email/internal notification if enabled. |

# **13. UI / екрани**

## **13.1 Navigation**

| **Menu**               | **Purpose**                                              |
|------------------------|----------------------------------------------------------|
| Обучители              | Trainer list, search, master data.                       |
| Възлагания             | Всички TrainerAssignment с workflow statuses и blockers. |
| Плащания към обучители | Payout queue + bank reconciliation.                      |
| Отчетност              | Compliance batches D1/D6/Art55/Art73.                    |
| Документи              | GeneratedDocument search/download/version history.       |
| Audit                  | Само за администратор/authorized review.                 |

## **13.2 Trainer detail**

- Header: code, name, masked personal ID, status.

- Tabs: Профил; Възлагания; Документи; Audit summary.

- IBAN се показва само маскирано; „reveal“ не е част от MVP UI, освен ако Security spec изрично го разреши.

- Създаване на ново възлагане от Trainer detail или Course detail.

## **13.3 Assignment workspace — основен екран**

| **Tab**      | **Съдържание**                                                          | **Основни действия**                   |
|--------------|-------------------------------------------------------------------------|----------------------------------------|
| Overview     | Course, trainer, service period, current status, blockers, next action. | State command buttons според guards.   |
| Contract     | Versions, current signed, generated files.                              | Create version, generate, mark signed. |
| Declarations | InsuranceDeclaration + month grid; TaxInstruction.                      | Create/confirm version.                |
| Acceptance   | Completion + acceptance versions.                                       | Complete, finalize acceptance.         |
| Calculation  | Draft/approved/superseded calculations; component breakdown.            | Calculate, compare, approve.           |
| Payout       | Net amount, due date, masked IBAN, reconciliation.                      | Approve, reconcile.                    |
| Compliance   | D1/D6/Art55/Art73 links/status.                                         | Open source batches.                   |
| Documents    | All generated docs by source/version.                                   | Download/inspect.                      |
| Audit        | Append-only event timeline.                                             | Read only.                             |

## **13.4 UI rule: next-action oriented**

Assignment detail винаги показва един „Next required action“ и отделен списък blockers. UI не кара потребителя да познава state machine. Backend остава authoritative и отхвърля невалидни действия независимо от UI.

# **14. API contract — Process B endpoints**

| **Method** | **Endpoint**                                     | **Role**         | **Purpose**                                    |
|------------|--------------------------------------------------|------------------|------------------------------------------------|
| GET        | /trainers                                        | ADMIN/ACCOUNTANT | List/filter trainers.                          |
| POST       | /trainers                                        | ADMIN            | Create trainer.                                |
| GET        | /trainers/{id}                                   | ADMIN/ACCOUNTANT | Trainer detail.                                |
| PATCH      | /trainers/{id}                                   | ADMIN            | Update mutable master data with lock_version.  |
| POST       | /trainer-assignments                             | ADMIN            | Create DRAFT assignment.                       |
| GET        | /trainer-assignments                             | ADMIN/ACCOUNTANT | List/filter by status/course/trainer.          |
| GET        | /trainer-assignments/{id}                        | ADMIN/ACCOUNTANT | Aggregate read model.                          |
| POST       | /trainer-assignments/{id}/contracts              | ADMIN            | Create contract version.                       |
| POST       | /contracts/{id}/generate                         | ADMIN            | Generate draft/final document.                 |
| POST       | /contracts/{id}/sign                             | ADMIN            | Lock signed version.                           |
| POST       | /trainer-assignments/{id}/insurance-declarations | ADMIN/ACCOUNTANT | Create declaration version + generated months. |
| POST       | /insurance-declarations/{id}/confirm             | ADMIN/ACCOUNTANT | Confirm declaration.                           |
| POST       | /trainer-assignments/{id}/tax-instructions       | ADMIN/ACCOUNTANT | Create tax instruction version.                |
| POST       | /tax-instructions/{id}/confirm                   | ADMIN/ACCOUNTANT | Confirm tax instruction.                       |
| POST       | /trainer-assignments/{id}/activate               | ADMIN            | CONTRACTED → ACTIVE.                           |
| POST       | /trainer-assignments/{id}/complete               | ADMIN            | ACTIVE → COMPLETED.                            |
| POST       | /trainer-assignments/{id}/acceptances            | ADMIN            | Create draft acceptance.                       |
| POST       | /acceptances/{id}/finalize                       | ADMIN            | Finalize acceptance + document.                |
| POST       | /trainer-assignments/{id}/calculations           | ACCOUNTANT       | Create DRAFT calculation.                      |
| POST       | /calculations/{id}/approve                       | ACCOUNTANT       | Approve/lock calculation.                      |
| POST       | /trainer-assignments/{id}/payout                 | ACCOUNTANT       | Create PLANNED payout if absent.               |
| POST       | /payouts/{id}/approve                            | ADMIN            | Approve payout.                                |
| POST       | /payouts/{id}/reconcile                          | ADMIN/ACCOUNTANT | Link OUT bank transaction.                     |
| POST       | /compliance/build                                | ACCOUNTANT       | Idempotent batch builder.                      |
| POST       | /compliance/{id}/ready                           | ACCOUNTANT       | Validate/lock payload.                         |
| POST       | /compliance/{id}/submit-record                   | ACCOUNTANT       | Record external submission.                    |
| POST       | /compliance/{id}/result                          | ACCOUNTANT       | Accepted/rejected result.                      |
| POST       | /trainer-assignments/{id}/close-reported         | ACCOUNTANT       | PAID → REPORTED when guards pass.              |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>API rule<br />
</strong>Всички mutating endpoints приемат request_id/idempotency key за actions, които могат да бъдат повторени от browser/network retry. Aggregate root mutations изискват lock_version или If-Match equivalent.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **15. Background jobs и system events**

| **Job/Event**             | **Trigger**                    | **Behavior**                                                                        |
|---------------------------|--------------------------------|-------------------------------------------------------------------------------------|
| AssignmentEligibilityScan | Daily                          | Маркира read-model flags eligible_for_activation/completion; не сменя legal status. |
| DueDateReminderJob        | Daily                          | Създава/изпраща reminders за contract, payout, compliance.                          |
| DocumentRenderJob         | Command/event                  | DOCX/PDF generation with template version + checksum.                               |
| BankImportProcessor       | Upload/import                  | Idempotent normalization of BankTransactions.                                       |
| PayoutMatchSuggestion     | New OUT transaction            | Предлага payout matches; no automatic PAID in MVP.                                  |
| ComplianceBuilder         | Manual + scheduled eligibility | Creates/rebuilds DRAFT batches idempotently.                                        |
| AnnualArt73Builder        | Year-end/manual                | Builds annual DRAFT batch from paid income.                                         |
| Backup/Integrity checks   | Infra schedule                 | Outside domain process, but verifies DB/doc availability.                           |

# **16. Validation и error catalog**

| **Code**    | **Symbol**                  | **Кога**                                             | **HTTP** |
|-------------|-----------------------------|------------------------------------------------------|----------|
| B-STATE-001 | INVALID_STATE               | Команда не е разрешена от текущия status.            | 409      |
| B-CONC-001  | VERSION_CONFLICT            | lock_version е остарял.                              | 409      |
| B-TRN-001   | TRAINER_DUPLICATE           | Съществува master със същия identity fingerprint.    | 409      |
| B-CTR-001   | CONTRACT_INPUT_INCOMPLETE   | Липсват данни за договор.                            | 422      |
| B-CTR-002   | CONTRACT_VERSION_CONFLICT   | Има competing signed/current version.                | 409      |
| B-INS-001   | MONTH_COVERAGE_INVALID      | Месеците не покриват service period точно.           | 422      |
| B-INS-002   | INSURANCE_FACTS_INCOMPLETE  | Липсва задължителен факт за месец.                   | 422      |
| B-TAX-001   | TAX_INSTRUCTION_INVALID     | Невалиден/непълен данъчен избор.                     | 422      |
| B-ACC-001   | ACCEPTANCE_REQUIRED         | Няма финализирано приемане.                          | 409      |
| B-CALC-001  | MISSING_LEGAL_INPUT         | Няма валиден rule set/declaration.                   | 422      |
| B-CALC-002  | INPUTS_CHANGED_RECALCULATE  | Snapshot inputs са променени след draft calculation. | 409      |
| B-PAY-001   | PAYOUT_BLOCKED              | Има blocker преди payout.                            | 409      |
| B-PAY-002   | AMOUNT_OR_CURRENCY_MISMATCH | Банковата операция не съвпада с payout.              | 409      |
| B-COMP-001  | COMPLIANCE_INCOMPLETE       | Не може REPORTED.                                    | 409      |
| B-COMP-002  | BATCH_ALREADY_FINAL         | Опит за rebuild на submitted/accepted batch.         | 409      |
| B-DOC-001   | DOCUMENT_TEMPLATE_MISSING   | Няма active template/exporter version.               | 422      |

# **17. Security, privacy и audit requirements**

| **Контрол**   | **Изискване**                                                                                       |
|---------------|-----------------------------------------------------------------------------------------------------|
| VPN + login   | Мрежовият достъп не заменя application authentication.                                              |
| RBAC          | Всеки command проверява role/permission server-side.                                                |
| Personal ID   | Encrypted at rest/app-level; fingerprint for duplicate search; masked in UI.                        |
| IBAN          | Encrypted; UI last4; никога plaintext в application logs/audit.                                     |
| Documents     | Private storage; download authorization; checksum; FINAL immutable.                                 |
| Audit         | CREATE/UPDATE/SIGN/CONFIRM/ACCEPT/APPROVE/PAY/RECONCILE/SUBMIT/RESULT/CANCEL.                       |
| Audit payload | IDs, status before/after, field names; без пълен ЕГН/IBAN.                                          |
| Exports       | Temporary plaintext payloads/files се генерират в controlled storage и се чистят по retention rule. |
| Backups       | Encrypted off-site; restore tests per infrastructure spec.                                          |

# **18. Concurrency, idempotency и transactions**

- Всички state transitions работят в една DB transaction: validate guards → write dependent entity/status → AuditEvent → commit.

- TrainerAssignment използва optimistic locking. При stale lock_version API връща 409, а UI презарежда latest state.

- Create calculation, create payout, bank import и compliance build имат deterministic idempotency keys.

- Не се допуска два APPROVED current calculations за едно assignment.

- Не се допуска повече от един non-cancelled TrainerPayout за текущия approved calculation.

- BankTransaction fingerprint е уникален за bank account; повторен import не създава дубликат.

- GeneratedDocument finalization е idempotent по source + version + content checksum.

# **19. Acceptance tests — минимален набор преди production**

| **ID**   | **Scenario**                              | **Given**                                                                                                                                                     | **Expected**                                                                                 |
|----------|-------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------|
| B-AT-001 | Happy path: 4-месечен стандартен обучител | Create trainer → assignment → signed contract → 4 month declaration → complete → accept → approve calc → payout → bank reconcile → compliance → annual art73. | Всички статути и snapshots са последователни; няма ръчно дублиране на стойности.             |
| B-AT-002 | Опит за calculation преди acceptance      | Assignment COMPLETED.                                                                                                                                         | 409 ACCEPTANCE_REQUIRED.                                                                     |
| B-AT-003 | Липсва месец в declaration                | 4-month service, 3 month rows.                                                                                                                                | Confirm blocked with MONTH_COVERAGE_INVALID.                                                 |
| B-AT-004 | Trainer insured elsewhere и max cap       | Other income near max.                                                                                                                                        | Civil contract insurable base is capped per month by rule set.                               |
| B-AT-005 | Не е insured elsewhere и под threshold    | Monthly apportioned income below applicable threshold.                                                                                                        | Payer insurance applicability follows rule set; details snapshot explains decision.          |
| B-AT-006 | Self-insured declaration                  | Confirmed self-insured tax/insurance facts.                                                                                                                   | Payer withholding/contribution branches follow rule set; no accidental standard withholding. |
| B-AT-007 | Q4 without election                       | Payment in Q4; q4_withholding_requested=false.                                                                                                                | No payer withheld advance tax; Art55 amount reflects not applicable for that payout.         |
| B-AT-008 | Q4 with election                          | Payment in Q4; confirmed written election=true.                                                                                                               | Withholding and Art55 inclusion follow active rule set.                                      |
| B-AT-009 | Contract amendment before calculation     | Signed v1, then signed v2.                                                                                                                                    | v1 preserved; v2 current; calculation references v2 explicitly.                              |
| B-AT-010 | Change Trainer IBAN after payout approval | Payout snapshot already approved.                                                                                                                             | Approved payout destination does not change.                                                 |
| B-AT-011 | Change LegalRuleSet after approval        | Calculation approved under old set.                                                                                                                           | Historical calculation unchanged.                                                            |
| B-AT-012 | Double click ApprovePayout                | Same idempotency key twice.                                                                                                                                   | One payout; second response returns existing result.                                         |
| B-AT-013 | Duplicate bank import                     | Same checksum imported twice.                                                                                                                                 | No duplicate transactions.                                                                   |
| B-AT-014 | Wrong amount reconciliation               | OUT amount != payout.                                                                                                                                         | 409 mismatch; payout remains APPROVED.                                                       |
| B-AT-015 | Rejected acceptance                       | Acceptance REJECTED.                                                                                                                                          | Assignment not ACCEPTED; calculate disabled.                                                 |
| B-AT-016 | Compliance rejection                      | Submitted batch rejected by NRA.                                                                                                                              | Original kept REJECTED; corrected draft is new batch/version.                                |
| B-AT-017 | Art73 aggregates multiple payouts         | Same trainer has multiple paid assignments in year.                                                                                                           | Annual payload uses all eligible paid facts with traceability.                               |
| B-AT-018 | Audit redaction                           | Update ID/IBAN.                                                                                                                                               | Audit shows field changed, not plaintext secret values.                                      |
| B-AT-019 | Concurrent edit                           | Two users update assignment.                                                                                                                                  | One succeeds; second receives VERSION_CONFLICT.                                              |
| B-AT-020 | Cancel before start                       | CONTRACTED but service not started.                                                                                                                           | Cancellation allowed with reason; after ACTIVE baseline blocks.                              |

# **20. Implementation order — vertical slices**

26. B0: Trainer CRUD + security/masking + audit.

27. B1: TrainerAssignment DRAFT + list/detail + state framework.

28. B2: TrainerContract versions + document generation + SIGNED locking.

29. B3: InsuranceDeclaration month grid + TrainerTaxInstruction + confirm/versioning.

30. B4: Activate/Complete + Acceptance + acceptance protocol.

31. B5: LegalRuleSet interface + deterministic FeeCalculation engine + unit tests.

32. B6: Calculation approval + document/SIPS eligibility.

33. B7: TrainerPayout + bank transaction reconciliation.

34. B8: ComplianceBatch builder for D1/D6/Art55.

35. B9: Annual Art73 builder + assignment REPORTED guard.

36. B10: hardening: permissions, idempotency, concurrency, error UX, load/restore/security tests.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Definition of done за slice<br />
</strong>Backend domain tests + migration + API endpoint + frontend screen/action + audit + permission test + error states + documentation. Не се приема само „работещ бутон“.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **21. Legal/compliance reference snapshot — 23.09.2026**

Този раздел е reference за имплементацията, а не заместител на отделния LEGAL_RULES документ. Производствените ставки/лимити/формати трябва да могат да се обновяват без промяна на бизнес кода и да бъдат прегледани от счетоводител преди activation.

| **Източник**                          | **Какво потвърждава за дизайна**                                                                                                                                                                                        | **Официален URL**                                                                                                        |
|---------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------|
| НОИ — лица без трудово правоотношение | Осигуряване зависи от статуса по друго основание и месечния доход; доходът е ограничен до максималния месечен осигурителен доход; официалният код за D1 за работа без трудово правоотношение е 14.                      | https://www.noi.bg/osiguriteli/osiguryavane_osiguriteli/osiguryavane-na-litsata-raboteshti-bez-trudovi-pravootnosheniya/ |
| НОИ — самоосигуряващи се лица         | При изплащане на доход по извънтрудово правоотношение на самоосигуряващо се лице възложителят не внася/удържа осигурителни вноски за този доход; доходът участва в окончателния размер по правилата за самоосигуряване. | https://www.noi.bg/samoosiguryavashti-se-lica/osiguriavane-samoosiguriavashti-lica/                                      |
| НАП — авансов данък                   | За доходи от друга стопанска дейност стандартно се прилага 10% върху данъчната основа след приложимите приспадания; IV тримесечие е специален случай с писмен избор за удържане.                                        | https://nra.bg/wps/portal/nra/taxes/godishen-danak-varhu-dohdite/avansov-danak-varhu-dohodite/                           |
| НАП — граждански договор              | Официална информация за данък, документиране и справката по чл. 73.                                                                                                                                                     | https://nra.bg/wps/portal/nra/taxes/godishen-danak-varhu-dohdite/grazhdanski-dogovor/                                    |
| НАП — чл. 73, ал. 1                   | Справката за доходи, различни от трудови, се подава електронно; срокът по общия ред е до 28 февруари на следващата година, с отделен срок за корекции.                                                                  | https://nra.bg/wps/portal/nra/uslugi/pdavane-na-informacia-za-izplateni-dohodi-razlichni-ot-trudovi/                     |
| НАП — Наредба Н-13                    | Официалните D1/D6 полета, срокове и формати са versioned external contract за exporter-а.                                                                                                                               | https://nra.bg/wps/wcm/connect/nra.bg25863/6011f79d-e75a-4765-ae5c-e20f949ebb20/%D0%9D%D0%A0\_%D0%9D13_2024.pdf          |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Legal rule activation gate<br />
</strong>Нова LegalRuleSet версия не става ACTIVE само защото е въведена от разработчик. Изисква review/approval от authorized accountant/admin, source reference и automated regression tests.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **22. Отворени решения за v0.2**

| **Тема**                            | **Baseline v0.1**                               | **Нужно решение**                                                     |
|-------------------------------------|-------------------------------------------------|-----------------------------------------------------------------------|
| Partial/split payout                | Не                                              | Проектира се само ако бизнесът реално го изисква.                     |
| Cancellation след ACTIVE            | Не                                              | Termination + partial fee/correction workflow.                        |
| Automatic bank transfer             | Не                                              | Отделна bank API/security spec.                                       |
| Automatic NRA submission            | Не                                              | Отделна integration/KEP spec; MVP record-only.                        |
| Digital signature of contracts      | Не е част от baseline                           | Може да се добави provider/integration.                               |
| Trainer portal                      | Няма                                            | Само ако реално намалява администрацията.                             |
| TELK/other special tax relief facts | Calculation engine трябва да може да се разшири | Добавят се с legal validation; не се импровизират като generic notes. |
| Cross-year service period           | Поддържа се логически                           | LegalRuleSet selection per month/year трябва да има regression tests. |

# **23. Definition of Process B complete**

Process B се счита за функционално завършен за MVP, когато стандартно възлагане може да премине от DRAFT до REPORTED без повторно ръчно въвеждане на едни и същи суми/лични данни; всяка критична стъпка е валидирана и audit-ната; правните/финансовите snapshots са immutable; банковото плащане е reconciled към реална транзакция; и compliance payload-ите се извеждат от одобрените source records.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Следващ документ<br />
</strong>04 — PROCESS A: Курсисти и приходи. След приключване на Process A и Process C се създават DATABASE_SCHEMA, API_SPEC, LEGAL_RULES, DOCUMENTS, SECURITY и TEST_PLAN като изпълними технически спецификации.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>
