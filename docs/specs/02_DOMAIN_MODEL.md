**02 — DOMAIN MODEL**

**Домейнов модел на системата**

Данни, обекти, връзки, жизнен цикъл и правила за бъдещата имплементация

| **Версия**              | 0.1                                                                         |
|-------------------------|-----------------------------------------------------------------------------|
| **Статус**              | Baseline / проектен модел преди детайлните процесни спецификации            |
| **Дата**                | 23.09.2026                                                                  |
| **Родителски документ** | 01 — Основен документ: Архитектура и концепция v0.1                         |
| **Предназначение**      | Източник на истина за обектите, връзките и базовата структура на PostgreSQL |
| **Следващ документ**    | 03 — Process B: Обучители, договори, хонорари и отчетност                   |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Роля на документа<br />
</strong>Този документ определя какви бизнес обекти съществуват и кои данни са първични. Процесните спецификации могат да добавят или уточняват полета, но не трябва да дублират източника на истина без изрично архитектурно решение.</th>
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
<th><strong>Ключов принцип<br />
</strong>DATA FIRST, DOCUMENTS SECOND. Word/PDF/XML файловете не са база данни. Те се генерират от versioned данни и се пазят като доказуем резултат от конкретно състояние на системата.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **Съдържание**

- 1\. Цел и граници на Domain Model

- 2\. Глобални конвенции за данните

- 3\. Каталог на обектите

- 4\. Core domain

- 5\. Shared banking domain

- 6\. Process B domain — обучители

- 7\. Process A domain — курсисти и приходи

- 8\. Compliance и фирмени експорти

- 9\. Документи, правни правила и audit

- 10\. Кардиналности и ownership

- 11\. Жизнен цикъл, immutable snapshots и версии

- 12\. Derived values — какво НЕ се пази като дублирани данни

- 13\. Сигурност и класификация на данните

- 14\. Базови DB constraints и индекси

- 15\. Out of scope и отворени решения за следващите спецификации

# **1. Цел и граници на Domain Model**

Целта е преди програмирането да се фиксира логическата структура на данните: кои са aggregate roots, кои са зависими записи, къде е източникът на истина и кои резултати се изчисляват вместо да се въвеждат повторно.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Важно<br />
</strong>Domain Model v0.1 не е окончателна SQL схема и не съдържа всички декларационни полета на НАП. Точните compliance payload-и се заключват в Process B/C. Въпреки това моделът е достатъчно точен, за да започне Core → Course → Trainer → TrainerAssignment vertical slice.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **1.1 Какво влиза**

| **Област** | **Влиза в модела**                                                    |
|------------|-----------------------------------------------------------------------|
| Core       | Company, User, Role, Course                                           |
| Банкиране  | Фирмени банкови сметки, импорт, банкови транзакции                    |
| Обучители  | Профил, възлагане, договор, декларация, приемане, калкулация, хонорар |
| Курсисти   | Курсист, записване, платец, план на плащане, вноски, разпределения    |
| Compliance | Пакети за подаване и техните позиции                                  |
| Документи  | Шаблони и генерирани файлове                                          |
| Правила    | Версионирани LegalRuleSet                                             |
| Контрол    | AuditEvent, exports                                                   |

## **1.2 Какво не влиза**

| **Извън обхват**                          | **Причина**                                                       |
|-------------------------------------------|-------------------------------------------------------------------|
| Присъствия, учебни материали, задачи, LMS | Водят се извън административната система.                         |
| Портал за курсисти                        | Курсистите нямат login в MVP.                                     |
| Портал за обучители                       | Обучителите нямат login в MVP.                                    |
| Пълно счетоводство / главна книга         | Системата подготвя данни и експорти, но не заменя счетоводен ERP. |
| Учебна програма и съдържание              | Не са необходими за финансово-административните процеси.          |

# **2. Глобални конвенции за данните**

| **Правило**      | **Решение**                                                                                                                  |
|------------------|------------------------------------------------------------------------------------------------------------------------------|
| Primary key      | UUID за всички бизнес таблици. Human-readable code е отделно поле и никога не е PK.                                          |
| Дата/час         | timestamptz в UTC; бизнес дати без час използват DATE.                                                                       |
| Пари             | NUMERIC(18,2); валута CHAR(3) по ISO 4217. Никога float/double за пари.                                                      |
| Проценти/ставки  | NUMERIC(10,6) или стойност в LegalRuleSet; не се hard-code-ват по UI.                                                        |
| JSONB            | Само за snapshots, rule parameters и декларационно-специфични детайли; не за основни searchable fields.                      |
| Human code       | Генерира се server-side и е immutable: CRS-..., TRN-..., TAS-..., ENR-....                                                   |
| Concurrent edit  | Aggregate roots използват lock_version / optimistic locking.                                                                 |
| Delete           | Правно/финансово значими записи не се hard-delete-ват. Използват се status, archive, supersede или reversal.                 |
| Sensitive values | ЕГН/идентификатор и IBAN се разглеждат като high-sensitive; в DB се предвижда encrypted value + fingerprint/last4 при нужда. |
| Audit            | Критичните промени се записват; audit payload не съдържа пълни чувствителни стойности.                                       |

## **2.1 Стандартни технически полета**

| **Поле**                | **Приложение**                                     |
|-------------------------|----------------------------------------------------|
| id                      | UUID primary key.                                  |
| created_at / created_by | Кога и от кого е създаден записът.                 |
| updated_at / updated_by | Само за mutable записи.                            |
| lock_version            | Оптимистично заключване на aggregate roots.        |
| status                  | Само когато обектът има реален business lifecycle. |
| version_no              | Само за versioned snapshots/документи/правила.     |

# **3. Каталог на обектите**

| **Област**   | **Entity**           | **Предназначение**                                                 |
|--------------|----------------------|--------------------------------------------------------------------|
| Core         | Company              | Конфигурация на юридическото лице.                                 |
| Core         | User                 | Вътрешен потребител.                                               |
| Core         | Role / UserRole      | RBAC роли и връзки.                                                |
| Core         | Course               | Централен бизнес обект, свързващ двата потока.                     |
| Banking      | BankAccount          | Фирмена банкова сметка.                                            |
| Banking      | BankImportBatch      | Един импорт на банков файл.                                        |
| Banking      | BankTransaction      | Реална входяща/изходяща банковa операция.                          |
| Trainers     | Trainer              | Мастер профил на обучител.                                         |
| Trainers     | TrainerAssignment    | Възлагане на конкретен обучител към конкретен курс; workflow root. |
| Trainers     | TrainerContract      | Версиониран договор/изменение.                                     |
| Trainers     | InsuranceDeclaration | Версионирана декларация за осигурителен статус.                    |
| Trainers     | InsuranceMonthStatus | Месечни данни към декларацията.                                    |
| Trainers     | Acceptance           | Приемане на работата.                                              |
| Trainers     | FeeCalculation       | Версионирана калкулация.                                           |
| Trainers     | TrainerPayout        | Логическо плащане на нетния хонорар.                               |
| Participants | Participant          | Минимален профил на курсист.                                       |
| Participants | Payer                | Външен платец — лице или организация.                              |
| Participants | Enrollment           | Записване на курсист в курс.                                       |
| Participants | PaymentPlan          | План за плащане на едно записване.                                 |
| Participants | Installment          | Една дължима вноска.                                               |
| Participants | PaymentAllocation    | Разпределение на реален банков превод към вноска.                  |
| Compliance   | ComplianceBatch      | Един декларационен/отчетен пакет за период.                        |
| Compliance   | ComplianceBatchItem  | Ред/позиция в пакета.                                              |
| Reporting    | AccountingExport     | Проследим export към счетоводство.                                 |
| Documents    | DocumentTemplate     | Версия на вътрешен шаблон.                                         |
| Documents    | GeneratedDocument    | Генериран и хеширан файл.                                          |
| Rules        | LegalRuleSet         | Версиониран набор правни/изчислителни параметри.                   |
| Audit        | AuditEvent           | Неизменима история на значими действия.                            |

# **4. Core domain**

<img src="assets/02/media/image1.png" style="width:6.6in;height:9.08724in" />

## **Company**

**Предназначение:** Юридическото лице, за което работи системата.

| **Поле**           | **Тип**      | **Задълж.** | **Правило / значение**         |
|--------------------|--------------|-------------|--------------------------------|
| id                 | UUID         | Да          | PK.                            |
| legal_name         | varchar(255) | Да          | Официално наименование.        |
| eik                | varchar(32)  | Да          | Уникален фирмен идентификатор. |
| registered_address | text         | Да          | Официален адрес.               |
| default_currency   | char(3)      | Да          | Базова валута за UI/defaults.  |
| status             | enum         | Да          | ACTIVE / INACTIVE.             |
| created_at         | timestamptz  | Да          | Системно.                      |

**Ключови правила:** MVP работи с една активна Company, но моделът не поставя фирмените параметри като hard-coded constants.

## **User / Role / UserRole**

**Предназначение:** Вътрешни служебни потребители и RBAC.

| **Поле**          | **Тип**      | **Задълж.** | **Правило / значение**                                     |
|-------------------|--------------|-------------|------------------------------------------------------------|
| User.id           | UUID         | Да          | PK.                                                        |
| User.email        | varchar(254) | Да          | Уникален login identifier.                                 |
| User.full_name    | varchar(255) | Да          | Име за audit/UI.                                           |
| User.auth_subject | varchar(255) | Не          | Subject от OIDC/външен identity provider, ако се използва. |
| User.status       | enum         | Да          | ACTIVE / LOCKED / DISABLED.                                |
| Role.code         | varchar(50)  | Да          | ADMIN / ACCOUNTANT в MVP.                                  |
| UserRole.user_id  | UUID FK      | Да          | Към User.                                                  |
| UserRole.role_id  | UUID FK      | Да          | Към Role.                                                  |

**Връзки:** User N:M Role чрез UserRole.

**Ключови правила:** VPN достъпът не заменя application login. Един потребител може да има повече от една роля.

## **Course**

**Предназначение:** Централен обект, който свързва записванията на курсисти и възлаганията на обучители.

| **Поле**       | **Тип**       | **Задълж.** | **Правило / значение**                                    |
|----------------|---------------|-------------|-----------------------------------------------------------|
| id             | UUID          | Да          | PK.                                                       |
| company_id     | UUID FK       | Да          | Към Company.                                              |
| code           | varchar(32)   | Да          | Уникален immutable human code, напр. CRS-2026-0001.       |
| catalog_code   | varchar(32)   | Не          | ID на курса в школата, напр. 01-PYTHON; не е уникален.    |
| name           | varchar(255)  | Да          | Наименование.                                             |
| start_date     | date          | Да          | Планирано начало.                                         |
| end_date       | date          | Да          | Планиран край; \>= start_date.                            |
| standard_price | numeric(18,2) | Не          | Default цена; Enrollment пази договорената snapshot цена. |
| currency       | char(3)       | Да          | Default валута.                                           |
| status         | enum          | Да          | DRAFT / OPEN / ACTIVE / COMPLETED / CANCELLED / ARCHIVED. |
| notes          | text          | Не          | Кратки административни бележки.                           |
| lock_version   | int           | Да          | Optimistic locking.                                       |

**Връзки:** Company 1:N Course; Course 1:N Enrollment; Course 1:N TrainerAssignment.

**Ключови правила:** Course не съдържа attendance, LMS, материали или задачи. COMPLETED не означава автоматично, че всички финансови процеси са приключени.

**Status flow (решено 2026-10-09):**

| От | Действие | Към | Правило |
|---|---|---|---|
| — | create | DRAFT | Нов курс винаги е DRAFT. |
| DRAFT | open | OPEN | Курсът приема записвания (04 A001). |
| OPEN | start | ACTIVE | |
| ACTIVE | complete | COMPLETED | Не означава финансово приключване. |
| DRAFT / OPEN | cancel | CANCELLED | Причина задължителна; ACTIVE курс не може да се отмени. |
| COMPLETED / CANCELLED | archive | ARCHIVED | Изисква COURSE_ARCHIVE. |

Преходите са само напред и ръчни (датите не ги блокират). Всеки преход се одитира.

# **5. Shared banking domain**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Архитектурно решение<br />
</strong>BankTransaction е общ системен обект и за входящите плащания от курсисти, и за изходящите плащания към обучители. Така банковият импорт, idempotency и reconciliation не се дублират в два различни процеса.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **BankAccount**

**Предназначение:** Фирмена банкова сметка, от която се импортират/съпоставят операции.

| **Поле**         | **Тип**      | **Задълж.** | **Правило / значение**                               |
|------------------|--------------|-------------|------------------------------------------------------|
| id               | UUID         | Да          | PK.                                                  |
| company_id       | UUID FK      | Да          | Към Company.                                         |
| iban_encrypted   | text/bytea   | Да          | Пълната стойност криптирана.                         |
| iban_fingerprint | char(64)     | Да          | HMAC/fingerprint за uniqueness/lookup без plaintext. |
| iban_last4       | char(4)      | Да          | За безопасно UI показване.                           |
| bank_name        | varchar(255) | Не          | Информационно.                                       |
| currency         | char(3)      | Да          | Валута на сметката.                                  |
| status           | enum         | Да          | ACTIVE / INACTIVE.                                   |

**Ключови правила:** Никога не се логва пълен IBAN. Един Company може да има повече от една сметка.

## **BankImportBatch**

**Предназначение:** Идемпотентен импорт на банков файл.

| **Поле**        | **Тип**      | **Задълж.** | **Правило / значение**                        |
|-----------------|--------------|-------------|-----------------------------------------------|
| id              | UUID         | Да          | PK.                                           |
| bank_account_id | UUID FK      | Да          | Към BankAccount.                              |
| source_filename | varchar(255) | Да          | Оригинално име.                               |
| source_checksum | char(64)     | Да          | Hash на файла; предотвратява повторен импорт. |
| imported_at     | timestamptz  | Да          | Дата/час.                                     |
| imported_by     | UUID FK      | Да          | User.                                         |
| row_count       | int          | Да          | Брой прочетени редове.                        |
| status          | enum         | Да          | IMPORTED / PARTIAL / REJECTED.                |
| error_summary   | text         | Не          | Без чувствителни данни.                       |

**Ключови правила:** Един и същ файл не се обработва втори път без изрично администраторско действие.

## **BankTransaction**

**Предназначение:** Нормализирана реална банкова операция.

| **Поле**                    | **Тип**       | **Задълж.** | **Правило / значение**                              |
|-----------------------------|---------------|-------------|-----------------------------------------------------|
| id                          | UUID          | Да          | PK.                                                 |
| bank_account_id             | UUID FK       | Да          | Фирмена сметка.                                     |
| import_batch_id             | UUID FK       | Не          | Към BankImportBatch; може да липсва при API import. |
| fingerprint                 | char(64)      | Да          | Уникален за сметка idempotency fingerprint.         |
| external_transaction_id     | varchar(255)  | Не          | ID от банката, ако има.                             |
| direction                   | enum          | Да          | IN / OUT.                                           |
| booking_date                | date          | Да          | Осчетоводена дата.                                  |
| value_date                  | date          | Не          | Вальор.                                             |
| amount                      | numeric(18,2) | Да          | Винаги положителна; direction носи знака.           |
| currency                    | char(3)       | Да          | Валута.                                             |
| counterparty_name           | varchar(255)  | Не          | Нормализирано име.                                  |
| counterparty_iban_encrypted | text/bytea    | Не          | Криптирано.                                         |
| counterparty_iban_last4     | char(4)       | Не          | За UI.                                              |
| payment_reference           | text          | Не          | Основание/референция.                               |
| reconciliation_status       | enum          | Да          | UNMATCHED / PARTIAL / MATCHED / IGNORED.            |

**Връзки:** BankAccount 1:N BankTransaction; BankTransaction 1:N PaymentAllocation; BankTransaction 0..1:1 TrainerPayout.

**Ключови правила:** Записът представлява факт от банковото извлечение и след импорт не се редактира като бизнес факт. Корекции са чрез reconciliation/ignore, не чрез промяна на сумата.

# **6. Process B domain — обучители**

<img src="assets/02/media/image2.png" style="width:7in;height:2.21203in" />

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Aggregate root<br />
</strong>TrainerAssignment е централният workflow root за Process B. Профилът Trainer е master data; договорът, декларациите, приемането, калкулацията и payout-ът принадлежат към конкретното възлагане, а не към обучителя като цяло.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **Trainer**

**Предназначение:** Мастер профил на физическото лице обучител.

| **Поле**                | **Тип**      | **Задълж.** | **Правило / значение**                       |
|-------------------------|--------------|-------------|----------------------------------------------|
| id                      | UUID         | Да          | PK.                                          |
| code                    | varchar(32)  | Да          | Immutable human code, напр. TRN-00025.       |
| first_name              | varchar(100) | Да          | Име.                                         |
| middle_name             | varchar(100) | Не          | Бащино име.                                  |
| last_name               | varchar(100) | Да          | Фамилия.                                     |
| personal_id_encrypted   | text/bytea   | Да          | ЕГН/ЛНЧ или друг идентификатор — криптирано. |
| personal_id_fingerprint | char(64)     | Да          | За duplicate detection/lookup.               |
| personal_id_last4       | char(4)      | Не          | Маскирано показване.                         |
| address                 | text         | Да          | Адрес за договорни документи.                |
| email                   | varchar(254) | Не          | Контакт.                                     |
| phone                   | varchar(32)  | Не          | Контакт.                                     |
| payout_iban_encrypted   | text/bytea   | Да          | Текущ IBAN за нови payout-и.                 |
| payout_iban_last4       | char(4)      | Да          | UI.                                          |
| status                  | enum         | Да          | ACTIVE / INACTIVE / ARCHIVED.                |
| lock_version            | int          | Да          | Optimistic locking.                          |

**Връзки:** Trainer 1:N TrainerAssignment.

**Ключови правила:** Промяна на IBAN не променя вече заключени payout/contract snapshots. Няма Trainer login в MVP.

## **TrainerAssignment**

**Предназначение:** Възлагане на работа на обучител за конкретен курс и основен state machine за Process B.

| **Поле**           | **Тип**      | **Задълж.** | **Правило / значение**                                                                                                              |
|--------------------|--------------|-------------|-------------------------------------------------------------------------------------------------------------------------------------|
| id                 | UUID         | Да          | PK.                                                                                                                                 |
| code               | varchar(32)  | Да          | Напр. TAS-2026-0018.                                                                                                                |
| trainer_id         | UUID FK      | Да          | Към Trainer.                                                                                                                        |
| course_id          | UUID FK      | Да          | Към Course.                                                                                                                         |
| assignment_label   | varchar(255) | Не          | Разграничение, ако един обучител има повече от едно възлагане в курса.                                                              |
| service_start_date | date         | Да          | Начало на възложената работа.                                                                                                       |
| service_end_date   | date         | Да          | Край; \>= start.                                                                                                                    |
| status             | enum         | Да          | DRAFT / CONTRACT_READY / CONTRACTED / ACTIVE / COMPLETED / ACCEPTED / CALCULATED / READY_FOR_PAYMENT / PAID / REPORTED / CANCELLED. |
| completed_at       | timestamptz  | Не          | Кога е маркирано изпълнено.                                                                                                         |
| notes              | text         | Не          | Административни бележки.                                                                                                            |
| lock_version       | int          | Да          | Optimistic locking.                                                                                                                 |

**Връзки:** Trainer N:1; Course N:1; 1:N contract/declaration/acceptance/calculation versions; 1:0..1 payout.

**Ключови правила:** Статусът се променя само през домейн команди, не чрез произволен UPDATE. Точните preconditions се описват в Process B spec.

## **TrainerContract**

**Предназначение:** Версиониран snapshot на договорните условия за едно TrainerAssignment.

| **Поле**               | **Тип**       | **Задълж.** | **Правило / значение**                                 |
|------------------------|---------------|-------------|--------------------------------------------------------|
| id                     | UUID          | Да          | PK.                                                    |
| assignment_id          | UUID FK       | Да          | Към TrainerAssignment.                                 |
| contract_number        | varchar(64)   | Да          | Human/деловоден номер.                                 |
| version_no             | int           | Да          | 1,2,...                                                |
| status                 | enum          | Да          | DRAFT / SIGNED / SUPERSEDED / TERMINATED / CANCELLED.  |
| gross_fee              | numeric(18,2) | Да          | Договорен брутен хонорар.                              |
| currency               | char(3)       | Да          | Валута.                                                |
| effective_from         | date          | Да          | Начало.                                                |
| effective_to           | date          | Да          | Край.                                                  |
| payment_event          | enum          | Да          | MVP: AFTER_ACCEPTANCE.                                 |
| payment_due_days       | int           | Да          | Дни след payment_event; 0 е допустимо.                 |
| signed_at              | timestamptz   | Не          | Кога е подписан.                                       |
| supersedes_contract_id | UUID FK       | Не          | Предходна версия.                                      |
| terms_snapshot         | jsonb         | Да          | Допълнителни договорни параметри за доказуем snapshot. |
| locked_at              | timestamptz   | Не          | След подписване/финализиране.                          |

**Връзки:** TrainerAssignment 1:N TrainerContract versions.

**Ключови правила:** За едно възлагане може да има много версии, но само една действаща подписана версия за даден момент. Старите версии не се редактират.

**Бележка:** *Точният механизъм за анекс/прекратяване се уточнява в Process B.*

## **InsuranceDeclaration / InsuranceMonthStatus**

**Предназначение:** Версионирана декларация и месечните факти, необходими за осигурителната калкулация.

| **Поле**                          | **Тип**       | **Задълж.** | **Правило / значение**                                         |
|-----------------------------------|---------------|-------------|----------------------------------------------------------------|
| Declaration.id                    | UUID          | Да          | PK.                                                            |
| Declaration.assignment_id         | UUID FK       | Да          | Към TrainerAssignment.                                         |
| Declaration.version_no            | int           | Да          | Версия.                                                        |
| Declaration.status                | enum          | Да          | DRAFT / CONFIRMED / SUPERSEDED.                                |
| Declaration.declared_at           | date          | Не          | Дата на декларацията.                                          |
| Month.id                          | UUID          | Да          | PK.                                                            |
| Month.declaration_id              | UUID FK       | Да          | Към декларацията.                                              |
| Month.period_month                | date          | Да          | Първи ден на месеца; уникален в декларацията.                  |
| Month.insured_on_other_ground     | bool          | Да          | Деклариран факт.                                               |
| Month.other_insurable_income      | numeric(18,2) | Не          | Деклариран доход по друго основание, ако е известен/необходим. |
| Month.max_income_declared_reached | bool          | Не          | Декларирано достигане на максимум, ако приложимо.              |
| Month.self_insured                | bool          | Не          | Деклариран статус, ако приложимо.                              |
| Month.notes                       | text          | Не          | Без свободно преписване на чувствителни данни.                 |

**Връзки:** TrainerAssignment 1:N InsuranceDeclaration; Declaration 1:N InsuranceMonthStatus.

**Ключови правила:** Калкулацията сочи конкретна CONFIRMED версия и пази snapshot. Стари декларации не се презаписват.

**Бележка:** *Точните задължителни полета се валидират с актуалните правила в Process B; този модел умишлено пази факти, а не резултати от изчисление.*

## **Acceptance**

**Предназначение:** Версиониран запис за приемане на извършената работа.

| **Поле**                 | **Тип**     | **Задълж.** | **Правило / значение**                                            |
|--------------------------|-------------|-------------|-------------------------------------------------------------------|
| id                       | UUID        | Да          | PK.                                                               |
| assignment_id            | UUID FK     | Да          | Към TrainerAssignment.                                            |
| version_no               | int         | Да          | Версия.                                                           |
| status                   | enum        | Да          | DRAFT / ACCEPTED / ACCEPTED_WITH_REMARKS / REJECTED / SUPERSEDED. |
| acceptance_date          | date        | Не          | Задължително при финализирано приемане.                           |
| remarks                  | text        | Не          | Забележки.                                                        |
| accepted_by              | UUID FK     | Не          | User.                                                             |
| locked_at                | timestamptz | Не          | След финализиране.                                                |
| supersedes_acceptance_id | UUID FK     | Не          | Предходна версия при корекция.                                    |

**Връзки:** TrainerAssignment 1:N Acceptance versions.

**Ключови правила:** Само финализирано ACCEPTED/ACCEPTED_WITH_REMARKS позволява калкулация/плащане според Process B.

## **FeeCalculation**

**Предназначение:** Версиониран и доказуем резултат от калкулацията на възнаграждението.

| **Поле**                 | **Тип**       | **Задълж.** | **Правило / значение**                              |
|--------------------------|---------------|-------------|-----------------------------------------------------|
| id                       | UUID          | Да          | PK.                                                 |
| assignment_id            | UUID FK       | Да          | Към TrainerAssignment.                              |
| version_no               | int           | Да          | Версия.                                             |
| contract_id              | UUID FK       | Да          | Точната договорна версия.                           |
| insurance_declaration_id | UUID FK       | Да          | Точната декларационна версия.                       |
| rule_set_id              | UUID FK       | Да          | LegalRuleSet, използван за изчислението.            |
| status                   | enum          | Да          | DRAFT / APPROVED / SUPERSEDED / VOID.               |
| currency                 | char(3)       | Да          | Валута.                                             |
| gross_amount             | numeric(18,2) | Да          | Брутно.                                             |
| recognized_expenses      | numeric(18,2) | Да          | Изчислена сума.                                     |
| insurable_base           | numeric(18,2) | Да          | Обща база; месечната разбивка е в details_snapshot. |
| employee_contributions   | numeric(18,2) | Да          | Лична част.                                         |
| employer_contributions   | numeric(18,2) | Да          | За сметка на фирмата.                               |
| tax_base                 | numeric(18,2) | Да          | Данъчна основа.                                     |
| withheld_tax             | numeric(18,2) | Да          | Удържан авансов данък.                              |
| net_amount               | numeric(18,2) | Да          | Сума към обучителя.                                 |
| employer_total_cost      | numeric(18,2) | Да          | Брутно + employer contributions, според правилата.  |
| details_snapshot         | jsonb         | Да          | Месечна разбивка + inputs + формулни резултати.     |
| calculated_at/by         | timestamp+FK  | Да          | Кой/кога.                                           |
| approved_at/by           | timestamp+FK  | Не          | Задължително за APPROVED.                           |
| locked_at                | timestamptz   | Не          | След одобрение.                                     |

**Връзки:** TrainerAssignment 1:N FeeCalculation; LegalRuleSet 1:N FeeCalculation.

**Ключови правила:** APPROVED калкулация е immutable. Корекция = нова версия, старата става SUPERSEDED. Не се преизчислява исторически при промяна на LegalRuleSet.

## **TrainerPayout**

**Предназначение:** Логическото плащане на нетната сума по одобрена калкулация.

| **Поле**                   | **Тип**       | **Задълж.** | **Правило / значение**                          |
|----------------------------|---------------|-------------|-------------------------------------------------|
| id                         | UUID          | Да          | PK.                                             |
| assignment_id              | UUID FK       | Да          | Към TrainerAssignment.                          |
| fee_calculation_id         | UUID FK       | Да          | Само APPROVED calculation.                      |
| amount                     | numeric(18,2) | Да          | По правило = net_amount.                        |
| currency                   | char(3)       | Да          | Валута.                                         |
| destination_iban_encrypted | text/bytea    | Да          | Snapshot на IBAN към момента на одобрение.      |
| destination_iban_last4     | char(4)       | Да          | UI.                                             |
| due_date                   | date          | Да          | Изчислен от договорното payment rule.           |
| status                     | enum          | Да          | PLANNED / APPROVED / PAID / FAILED / CANCELLED. |
| approved_at/by             | timestamp+FK  | Не          | Одобрение за плащане.                           |
| bank_transaction_id        | UUID FK       | Не          | Изходяща BankTransaction след reconciliation.   |
| paid_at                    | timestamptz   | Не          | Фактическо плащане.                             |

**Връзки:** FeeCalculation 1:0..1 TrainerPayout; BankTransaction 0..1:1 TrainerPayout.

**Ключови правила:** В MVP един одобрен calculation има максимум един логически payout. Split/partial payout се разглежда само ако Process B го изисква.

# **7. Process A domain — курсисти и приходи**

<img src="assets/02/media/image3.png" style="width:7in;height:2.44094in" />

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Минимализиране на лични данни<br />
</strong>Participant не пази ЕГН в baseline модела. Ако по-късно конкретен законов/документен процес изисква допълнителен идентификатор, той се добавя само след изрично решение в Process A.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **Participant**

**Предназначение:** Минимален административен профил на курсист без login.

| **Поле**   | **Тип**      | **Задълж.** | **Правило / значение**            |
|------------|--------------|-------------|-----------------------------------|
| id         | UUID         | Да          | PK.                               |
| code       | varchar(32)  | Да          | Immutable code, напр. PTC-000123. |
| first_name | varchar(100) | Да          | Име.                              |
| last_name  | varchar(100) | Да          | Фамилия.                          |
| email      | varchar(254) | Не          | Контакт.                          |
| phone      | varchar(32)  | Не          | Контакт.                          |
| status     | enum         | Да          | ACTIVE / ARCHIVED.                |
| created_at | timestamptz  | Да          | Системно.                         |

**Връзки:** Participant 1:N Enrollment.

**Ключови правила:** Няма authentication fields. Не се пазят attendance/LMS данни.

## **Payer**

**Предназначение:** Външен платец, когато платецът не е самият курсист.

| **Поле**           | **Тип**      | **Задълж.** | **Правило / значение**                    |
|--------------------|--------------|-------------|-------------------------------------------|
| id                 | UUID         | Да          | PK.                                       |
| type               | enum         | Да          | PERSON / ORGANIZATION.                    |
| display_name       | varchar(255) | Да          | Име/фирма.                                |
| company_identifier | varchar(32)  | Не          | ЕИК/идентификатор при организация.        |
| billing_address    | text         | Не          | Само ако е нужен за фактуриране/документ. |
| email              | varchar(254) | Не          | Контакт за финансов документ.             |
| phone              | varchar(32)  | Не          | Контакт.                                  |
| status             | enum         | Да          | ACTIVE / ARCHIVED.                        |

**Връзки:** Payer 1:N Enrollment (само когато payer_mode=EXTERNAL).

**Ключови правила:** Ако курсистът плаща сам, не е задължително да се дублира като Payer.

## **Enrollment**

**Предназначение:** Записване на един Participant в един Course и финансовият root на Process A.

| **Поле**            | **Тип**       | **Задълж.** | **Правило / значение**                    |
|---------------------|---------------|-------------|-------------------------------------------|
| id                  | UUID          | Да          | PK.                                       |
| code                | varchar(32)   | Да          | Напр. ENR-2026-00251.                     |
| course_id           | UUID FK       | Да          | Към Course.                               |
| participant_id      | UUID FK       | Да          | Към Participant.                          |
| payer_mode          | enum          | Да          | SELF / EXTERNAL.                          |
| payer_id            | UUID FK       | Не          | Задължително при EXTERNAL.                |
| list_price_snapshot | numeric(18,2) | Да          | Стандартна цена към момента на записване. |
| discount_amount     | numeric(18,2) | Да          | Default 0.                                |
| agreed_price        | numeric(18,2) | Да          | Крайна дължима цена.                      |
| currency            | char(3)       | Да          | Валута.                                   |
| invoice_requested   | bool          | Да          | Флаг за последващ документен процес.      |
| registered_at       | timestamptz   | Да          | Кога е записан.                           |
| status              | enum          | Да          | ACTIVE / CANCELLED / CLOSED.              |
| cancellation_reason | text          | Не          | При CANCELLED.                            |
| lock_version        | int           | Да          | Optimistic locking.                       |

**Връзки:** Course 1:N Enrollment; Participant 1:N Enrollment; Enrollment 1:1 PaymentPlan.

**Ключови правила:** agreed_price е authoritative amount за това записване. „Платено“, „остатък“ и „просрочено“ са derived, не ръчни полета.

## **PaymentPlan / Installment**

**Предназначение:** Гъвкав план за едно или произволен брой плащания.

| **Поле**                | **Тип**       | **Задълж.** | **Правило / значение**                    |
|-------------------------|---------------|-------------|-------------------------------------------|
| Plan.id                 | UUID          | Да          | PK.                                       |
| Plan.enrollment_id      | UUID FK       | Да          | UNIQUE — един активен план за Enrollment. |
| Plan.plan_type          | enum          | Да          | ONE_TIME / FIXED_INSTALLMENTS / CUSTOM.   |
| Plan.total_amount       | numeric(18,2) | Да          | = Enrollment.agreed_price.                |
| Plan.currency           | char(3)       | Да          | Същата валута.                            |
| Plan.status             | enum          | Да          | ACTIVE / COMPLETED / CANCELLED.           |
| Installment.id          | UUID          | Да          | PK.                                       |
| Installment.plan_id     | UUID FK       | Да          | Към plan.                                 |
| Installment.sequence_no | int           | Да          | Уникален в плана.                         |
| Installment.due_date    | date          | Да          | Падеж.                                    |
| Installment.amount      | numeric(18,2) | Да          | \> 0.                                     |
| Installment.description | varchar(255)  | Не          | Напр. „Вноска 2 от 4“.                    |

**Връзки:** Enrollment 1:1 PaymentPlan; PaymentPlan 1:N Installment.

**Ключови правила:** Сумата на вноските трябва да е равна на total_amount. paid_amount, balance и status на вноска се изчисляват от PaymentAllocation + date.

## **PaymentAllocation**

**Предназначение:** Неизменим запис, който разпределя входящ BankTransaction към конкретна Installment.

| **Поле**               | **Тип**       | **Задълж.** | **Правило / значение**     |
|------------------------|---------------|-------------|----------------------------|
| id                     | UUID          | Да          | PK.                        |
| bank_transaction_id    | UUID FK       | Да          | Транзакция с direction=IN. |
| installment_id         | UUID FK       | Да          | Към Installment.           |
| allocation_type        | enum          | Да          | APPLY / REVERSAL.          |
| amount                 | numeric(18,2) | Да          | Положителна стойност.      |
| reverses_allocation_id | UUID FK       | Не          | Задължително при REVERSAL. |
| created_at             | timestamptz   | Да          | Системно.                  |
| created_by             | UUID FK       | Да          | User/system.               |

**Връзки:** BankTransaction 1:N PaymentAllocation; Installment 1:N PaymentAllocation.

**Ключови правила:** Allocation не се DELETE/EDIT след финализиране; грешка се коригира с REVERSAL. Сума от активните разпределения не може да надвишава наличната сума на транзакцията без изрично бизнес правило.

**Бележка:** *Refund flow не е включен в v0.1; ще се реши в Process A.*

# **8. Compliance и фирмени експорти**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Важно<br />
</strong>Д1, Д6, чл. 55 и чл. 73 не са просто „полета на обучителя“. Някои са person/month, други са фирмени агрегати. Затова моделът използва ComplianceBatch + items, а точният payload за всеки тип ще бъде дефиниран отделно.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **ComplianceBatch**

**Предназначение:** Един пакет за декларация/отчет за определен период.

| **Поле**           | **Тип**      | **Задълж.** | **Правило / значение**                                       |
|--------------------|--------------|-------------|--------------------------------------------------------------|
| id                 | UUID         | Да          | PK.                                                          |
| company_id         | UUID FK      | Да          | Към Company.                                                 |
| type               | enum         | Да          | D1 / D6 / ART55 / ART73 / OTHER.                             |
| period_start       | date         | Да          | Начало на отчетния период.                                   |
| period_end         | date         | Да          | Край.                                                        |
| due_date           | date         | Да          | Срок.                                                        |
| status             | enum         | Да          | DRAFT / READY / SUBMITTED / ACCEPTED / REJECTED / CANCELLED. |
| submitted_at       | timestamptz  | Не          | Фактическо подаване.                                         |
| submitted_by       | UUID FK      | Не          | User.                                                        |
| external_reference | varchar(255) | Не          | Входящ номер/референция.                                     |
| response_summary   | text         | Не          | Резултат без чувствителни payload-и.                         |

**Връзки:** Company 1:N ComplianceBatch; Batch 1:N ComplianceBatchItem.

**Ключови правила:** Batch е фирмен контейнер и може да съдържа данни от много обучители/калкулации.

## **ComplianceBatchItem**

**Предназначение:** Типизиран ред/позиция, която участва в ComplianceBatch.

| **Поле**           | **Тип**       | **Задълж.** | **Правило / значение**                            |
|--------------------|---------------|-------------|---------------------------------------------------|
| id                 | UUID          | Да          | PK.                                               |
| batch_id           | UUID FK       | Да          | Към ComplianceBatch.                              |
| item_kind          | enum          | Да          | PERSON_MONTH / CALCULATION / PAYOUT / AGGREGATE.  |
| trainer_id         | UUID FK       | Не          | При person-level item.                            |
| assignment_id      | UUID FK       | Не          | При нужда от traceability.                        |
| fee_calculation_id | UUID FK       | Не          | Източник на изчислени стойности.                  |
| period_month       | date          | Не          | При месечен ред.                                  |
| amount             | numeric(18,2) | Не          | Когато декларационният ред има една основна сума. |
| details            | jsonb         | Да          | Type-specific structured payload.                 |

**Ключови правила:** details има валидирана schema според batch.type/item_kind; не е произволен dumping ground. Точните schemas се описват в Process B/C.

## **AccountingExport**

**Предназначение:** Проследим файл/пакет, подготвен за външно счетоводство.

| **Поле**              | **Тип**      | **Задълж.** | **Правило / значение**                     |
|-----------------------|--------------|-------------|--------------------------------------------|
| id                    | UUID         | Да          | PK.                                        |
| company_id            | UUID FK      | Да          | Към Company.                               |
| export_type           | enum         | Да          | Определя формат/предназначение.            |
| period_start          | date         | Да          | Период.                                    |
| period_end            | date         | Да          | Период.                                    |
| status                | enum         | Да          | GENERATED / DELIVERED / SUPERSEDED / VOID. |
| generated_document_id | UUID FK      | Не          | Към GeneratedDocument.                     |
| payload_checksum      | char(64)     | Да          | Hash на логическия export payload.         |
| created_at/by         | timestamp+FK | Да          | Traceability.                              |

**Ключови правила:** Monthly/Annual summaries по подразбиране са derived reports, не отделни таблици. Persist-ваме само доказуеми exports/snapshots.

# **9. Документи, правни правила и audit**

<img src="assets/02/media/image4.png" style="width:6.6in;height:3.33225in" />

## **DocumentTemplate**

**Предназначение:** Версиониран шаблон за вътрешно генериран документ.

| **Поле**      | **Тип**     | **Задълж.** | **Правило / значение**                                           |
|---------------|-------------|-------------|------------------------------------------------------------------|
| id            | UUID        | Да          | PK.                                                              |
| code          | varchar(64) | Да          | Напр. TRAINER_CONTRACT.                                          |
| document_type | enum        | Да          | CONTRACT / INSURANCE_DECLARATION / ACCEPTANCE / INFO_SHEET / ... |
| version_no    | int         | Да          | Версия.                                                          |
| valid_from    | date        | Да          | Начало на валидност.                                             |
| valid_to      | date        | Не          | Край.                                                            |
| status        | enum        | Да          | DRAFT / ACTIVE / RETIRED.                                        |
| storage_key   | text        | Да          | Път/ключ в document storage.                                     |
| checksum      | char(64)    | Да          | Hash на шаблона.                                                 |

**Ключови правила:** Активиран template е immutable; промяна = нова версия.

## **GeneratedDocument**

**Предназначение:** Файл, произведен от данните и конкретна версия на template/официален exporter.

| **Поле**        | **Тип**      | **Задълж.** | **Правило / значение**                                  |
|-----------------|--------------|-------------|---------------------------------------------------------|
| id              | UUID         | Да          | PK.                                                     |
| document_type   | enum         | Да          | Тип.                                                    |
| template_id     | UUID FK      | Не          | NULL при официален машинен export без template.         |
| source_type     | varchar(64)  | Да          | Напр. TRAINER_CONTRACT / ACCEPTANCE / COMPLIANCE_BATCH. |
| source_id       | UUID         | Да          | ID на източника.                                        |
| version_no      | int          | Да          | Версия на generated output.                             |
| status          | enum         | Да          | GENERATED / FINAL / SUPERSEDED / VOID.                  |
| storage_key     | text         | Да          | Object/file storage key.                                |
| mime_type       | varchar(100) | Да          | PDF/DOCX/XML/CSV/...                                    |
| checksum        | char(64)     | Да          | Hash на съдържанието.                                   |
| generated_at/by | timestamp+FK | Да          | Traceability.                                           |
| finalized_at    | timestamptz  | Не          | При FINAL.                                              |

**Ключови правила:** Файлът не е source of truth. При FINAL се пази неизменимо. Ново съдържание = нова версия.

## **LegalRuleSet**

**Предназначение:** Версиониран набор от параметри, използвани от calculation/compliance engine.

| **Поле**     | **Тип**     | **Задълж.** | **Правило / значение**                  |
|--------------|-------------|-------------|-----------------------------------------|
| id           | UUID        | Да          | PK.                                     |
| code         | varchar(64) | Да          | Напр. BG-2026-02.                       |
| jurisdiction | char(2)     | Да          | BG в baseline.                          |
| version_no   | int         | Да          | Версия.                                 |
| valid_from   | date        | Да          | Валидност.                              |
| valid_to     | date        | Не          | Край.                                   |
| status       | enum        | Да          | DRAFT / ACTIVE / RETIRED.               |
| parameters   | jsonb       | Да          | Ставки, лимити и други параметри.       |
| source_notes | text        | Не          | Описание/официални източници за review. |
| checksum     | char(64)    | Да          | Hash на нормализирания rule payload.    |

**Връзки:** LegalRuleSet 1:N FeeCalculation.

**Ключови правила:** Активен rule set е immutable. Нова законова стойност = нов rule set/версия. Няма silent retroactive recalculation.

## **AuditEvent**

**Предназначение:** Append-only история на значими действия.

| **Поле**      | **Тип**     | **Задълж.** | **Правило / значение**                                        |
|---------------|-------------|-------------|---------------------------------------------------------------|
| id            | UUID        | Да          | PK.                                                           |
| actor_user_id | UUID FK     | Не          | NULL = SYSTEM.                                                |
| entity_type   | varchar(64) | Да          | Тип на обекта.                                                |
| entity_id     | UUID        | Да          | Обект.                                                        |
| action        | varchar(64) | Да          | CREATE / UPDATE / APPROVE / GENERATE / SUBMIT / REVERSE / ... |
| occurred_at   | timestamptz | Да          | UTC.                                                          |
| request_id    | varchar(64) | Не          | Корелация с request/job.                                      |
| ip_address    | inet        | Не          | Само административен контекст.                                |
| changes       | jsonb       | Да          | Редактирани/маскирани промени; без plaintext ЕГН/IBAN.        |

**Ключови правила:** Append-only; приложението няма „edit audit event“. За критични approval операции се пази преди/след status + IDs, не чувствителни стойности.

# **10. Кардиналности и ownership**

| **От**               | **Към**              | **Кардиналност** | **Ownership / правило**                            |
|----------------------|----------------------|------------------|----------------------------------------------------|
| Company              | Course               | 1:N              | Course принадлежи на Company.                      |
| Company              | BankAccount          | 1:N              | Фирмени сметки.                                    |
| User                 | Role                 | N:M              | Чрез UserRole.                                     |
| Course               | Enrollment           | 1:N              | Курсът има записвания.                             |
| Participant          | Enrollment           | 1:N              | Курсист може да участва в много курсове.           |
| Enrollment           | PaymentPlan          | 1:1              | В baseline всеки enrollment има точно един план.   |
| PaymentPlan          | Installment          | 1:N              | 1 или повече вноски.                               |
| BankTransaction      | PaymentAllocation    | 1:N              | Един превод може да покрие много вноски.           |
| Installment          | PaymentAllocation    | 1:N              | Една вноска може да бъде покрита от много преводи. |
| Course               | TrainerAssignment    | 1:N              | Курсът може да има много възлагания.               |
| Trainer              | TrainerAssignment    | 1:N              | Обучителят може да има много възлагания.           |
| TrainerAssignment    | TrainerContract      | 1:N              | Версии/изменения.                                  |
| TrainerAssignment    | InsuranceDeclaration | 1:N              | Версии.                                            |
| InsuranceDeclaration | InsuranceMonthStatus | 1:N              | Месечни редове.                                    |
| TrainerAssignment    | Acceptance           | 1:N              | Версии/корекции.                                   |
| TrainerAssignment    | FeeCalculation       | 1:N              | Калкулационни версии.                              |
| FeeCalculation       | TrainerPayout        | 1:0..1           | Един payout в MVP.                                 |
| BankTransaction      | TrainerPayout        | 1:0..1           | Reconciliation на изходящ превод.                  |
| ComplianceBatch      | ComplianceBatchItem  | 1:N              | Позиции на декларационния пакет.                   |
| DocumentTemplate     | GeneratedDocument    | 1:N              | Документи от конкретна template версия.            |

# **11. Жизнен цикъл, immutable snapshots и версии**

| **Категория**       | **Обекти**                                                                                        | **Поведение**                                                                                 |
|---------------------|---------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| Mutable master data | Company, User, Course, Trainer, Participant, Payer                                                | Редактират се с audit; съществуващите правни/финансови snapshots не се променят ретроактивно. |
| Workflow roots      | TrainerAssignment, Enrollment                                                                     | Status changes само през бизнес команди и валидирани преходи.                                 |
| Versioned snapshots | TrainerContract, InsuranceDeclaration, Acceptance, FeeCalculation, DocumentTemplate, LegalRuleSet | Нова корекция = нова версия; старата се SUPERSEDE-ва/retire-ва.                               |
| External facts      | BankTransaction                                                                                   | Не се редактира като факт; reconciliation е отделен слой.                                     |
| Financial mapping   | PaymentAllocation                                                                                 | Корекция чрез REVERSAL, не delete.                                                            |
| Final documents     | GeneratedDocument FINAL                                                                           | Immutable file + checksum; нова версия при корекция.                                          |
| Audit               | AuditEvent                                                                                        | Append-only.                                                                                  |

## **11.1 Snapshot правило**

Когато master data може да се промени по-късно, финансовият/правният обект пази стойността, която е била валидна при действието. Пример: Trainer.payout_iban може да се смени, но TrainerPayout.destination_iban остава snapshot на сметката, към която е одобрено конкретното плащане.

# **12. Derived values — какво НЕ се пази като дублирани данни**

| **Derived value**               | **Източник**                                    | **Решение**                                                      |
|---------------------------------|-------------------------------------------------|------------------------------------------------------------------|
| Платено по Enrollment           | SUM на активните PaymentAllocation към вноските | Не се въвежда ръчно.                                             |
| Остатък                         | Enrollment.agreed_price - платено               | Derived.                                                         |
| Статус на Installment           | due_date + allocated amount                     | Derived: UNPAID / PARTIAL / PAID / OVERDUE.                      |
| Статус на банково разпределение | SUM allocations спрямо transaction.amount       | Derived + reconciliation_status за workflow.                     |
| Текущ договор                   | Последната действаща signed contract version    | Query/view, не копиране на стойности в Assignment.               |
| Текуща декларация               | CONFIRMED version, която не е SUPERSEDED        | Query/view.                                                      |
| Годишни/месечни справки         | Агрегирани факти от transactions/calculations   | Report/view; persist само export snapshot, ако е изпратен навън. |
| Course profitability            | Приходи - релевантни разходи                    | Report; не е master field на Course.                             |

# **13. Сигурност и класификация на данните**

| **Клас**       | **Примери**                                        | **Изискване**                                                                                                  |
|----------------|----------------------------------------------------|----------------------------------------------------------------------------------------------------------------|
| INTERNAL       | Course name, status, internal codes                | Само authenticated/VPN users.                                                                                  |
| CONFIDENTIAL   | Цени, хонорари, калкулации, contracts metadata     | RBAC + audit.                                                                                                  |
| HIGH-SENSITIVE | ЕГН/ЛНЧ, IBAN, договорни PDF-и, осигурителни данни | Encryption at rest/app-level където е приложимо; masked UI; забрана за plaintext logs; ограничени permissions. |
| SYSTEM         | password/auth secrets, encryption keys             | Извън DB/domain; secret manager/environment; никога в audit/document.                                          |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Data minimization<br />
</strong>Не събираме данни само „за всеки случай“. Participant няма ЕГН в baseline. Payer billing данни се пазят само когато са нужни за фактуриране/документ. Точните retention срокове ще бъдат отделна security/legal спецификация.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **14. Базови DB constraints и индекси**

| **Тип**                       | **Правило**                                                                                                                                                                    |
|-------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| UNIQUE                        | Company.eik; Course.code; Trainer.code; Participant.code; Enrollment.code; TrainerAssignment.code.                                                                             |
| UNIQUE                        | BankAccount(company_id, iban_fingerprint); BankImportBatch(bank_account_id, source_checksum); BankTransaction(bank_account_id, fingerprint).                                   |
| UNIQUE                        | PaymentPlan.enrollment_id; Installment(plan_id, sequence_no).                                                                                                                  |
| UNIQUE                        | TrainerContract(assignment_id, version_no); InsuranceDeclaration(assignment_id, version_no); Acceptance(assignment_id, version_no); FeeCalculation(assignment_id, version_no). |
| CHECK                         | Course.end_date \>= start_date; TrainerAssignment.service_end_date \>= service_start_date; positive monetary amounts where appropriate.                                        |
| CHECK                         | Enrollment.payer_mode=EXTERNAL ⇒ payer_id IS NOT NULL; SELF ⇒ payer_id may be NULL.                                                                                            |
| CHECK                         | PaymentPlan.total_amount = Enrollment.agreed_price enforced at domain transaction level; sum(installments)=plan total before activation.                                       |
| FK                            | Всички FK имат explicit on-delete policy; финансови/правни children обичайно RESTRICT, не CASCADE.                                                                             |
| INDEX                         | Status + date indexes за Course, TrainerAssignment, Enrollment, ComplianceBatch.                                                                                               |
| INDEX                         | Installment.due_date; BankTransaction.booking_date; FeeCalculation.assignment_id/status; GeneratedDocument(source_type, source_id).                                            |
| PARTIAL UNIQUE / domain guard | Само една текуща подписана договорна версия и една текуща confirmed декларация за assignment.                                                                                  |
| TRANSACTIONAL                 | Смяна на workflow status + dependent record + AuditEvent се записват в една DB transaction.                                                                                    |

# **15. Out of scope и отворени решения за следващите спецификации**

| **Тема**                            | **Статус в v0.1**                                                       | **Къде се решава** |
|-------------------------------------|-------------------------------------------------------------------------|--------------------|
| Split/partial payout към обучител   | Не е активиран; baseline е едно логическо плащане.                      | Process B          |
| Refund към курсист                  | Не е моделиран като отделен aggregate.                                  | Process A          |
| Точни осигурителни полета по месеци | Основата е моделирана, schema предстои юридическа/счетоводна валидация. | Process B          |
| Точен D1/D6/чл.55/чл.73 payload     | ComplianceBatch моделът е готов; полетата по вид предстоят.             | Process B/C        |
| Фактуриране                         | Enrollment има invoice_requested; документният поток предстои.          | Process A          |
| OIDC срещу local auth               | User model поддържа OIDC subject; изборът е infra/security решение.     | INF/Security       |
| Retention/anonymization             | Архитектурно предвидено, но сроковете не са фиксирани.                  | Security/Legal     |
| Accounting export format            | AccountingExport е контейнер; форматът зависи от счетоводния софтуер.   | Process C          |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Готовност за код<br />
</strong>След приемане на Domain Model v0.1 може да започне техническият vertical slice: Company/User/Role → Course CRUD → Trainer CRUD → TrainerAssignment DRAFT. Process B ще заключи последващите state transitions и compliance rules преди тяхната имплементация.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **Следващи документи**

- 03 — Process B: Обучители, договори, хонорари и отчетност

- 04 — Process A: Курсисти и приходи

- 05 — Process C: Фирмени отчети и счетоводни експорти

- След тях: API_SPEC, DATABASE_SCHEMA, SECURITY, DOCUMENTS, LEGAL_RULES, TEST_PLAN, DEPLOYMENT
