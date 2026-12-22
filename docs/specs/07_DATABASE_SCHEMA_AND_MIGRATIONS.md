**07 — DATABASE SCHEMA & MIGRATIONS**

**PostgreSQL relational schema, constraints, indexes and Django migration policy**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                |
|----------------------|-------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                         |
| Статус               | Implementation baseline за PostgreSQL и Django migrations                                                             |
| Дата                 | 23.09.2026                                                                                                  |
| Родителски документи | 01 Architecture; 02 Domain Model; 03 Process B; 04 Process A; 05 Process C; 06 Shared Application Contracts |
| СУБД                 | PostgreSQL; един application schema: app                                                                    |
| ORM / migrations     | Django ORM + Django migrations                                                                                    |
| Принцип              | DB пази integrity и история; бизнес state transitions остават в domain services                             |
| Цел                  | След приемане на 07 може да започне създаване на ORM models + първата migration chain                       |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Authoritative consolidation<br />
</strong>07 консолидира schema delta-ите от 03, 04, 05 и shared primitives от 06. Когато 02 е по-старо от конкретен process delta, този документ използва по-новото решение и го прави част от реалната SQL схема.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, обхват и source-of-truth ред**

Този документ превежда логическия Domain Model в конкретна PostgreSQL схема. Той фиксира таблици, колони, SQL типове, foreign keys, uniqueness, CHECK constraints, индекси, derived views и migration workflow. Не пренася бизнес формули в SQL и не позволява директна промяна на workflow status извън domain service слоя.

| **Приоритет** | **Документ**          | **Какво определя**                                     |
|---------------|-----------------------|--------------------------------------------------------|
| 1             | 01 — Architecture     | Граници, stack, modular monolith, security model.      |
| 2             | 02 — Domain Model     | Основни entities и ownership.                          |
| 3             | 03/04/05 — Processes  | По-нови domain delta-и и business lifecycle.           |
| 4             | 06 — Shared Contracts | RBAC, sessions, idempotency, jobs, outbox, audit.      |
| 5             | 07 — Database Schema  | Конкретното PostgreSQL представяне на горните решения. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Няма скрита бизнес логика в DB<br />
</strong>PostgreSQL enforce-ва structural invariants: FK, UNIQUE, CHECK, NOT NULL, transaction/locking. Изчислителни правила, state transitions, due-date logic и legal decisions се изпълняват в Django domain services (services layer) и се тестват там.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **2. PostgreSQL conventions**

<img src="assets/07/media/image1.png" style="width:6.7in;height:2.26169in" />

## **2.1 Schema, naming и ownership**

| **Тема**          | **Решение**                                                                                              |
|-------------------|----------------------------------------------------------------------------------------------------------|
| PostgreSQL schema | Всички application tables/views са в schema app. Не се правят отделни DB schemas по модул.               |
| Table names       | plural snake_case: trainer_assignments, bank_transactions.                                               |
| Column names      | snake_case.                                                                                              |
| PK                | id UUID NOT NULL PRIMARY KEY; UUID се генерира в application layer.                                      |
| FK names          | fk\_\<table\>\_\_\<column\>\_\_\<target\>.                                                               |
| Unique names      | uq\_\<table\>\_\_\<columns\>.                                                                            |
| Check names       | ck\_\<table\>\_\_\<meaning\>.                                                                            |
| Index names       | ix\_\<table\>\_\_\<columns_or_purpose\>.                                                                 |
| Migration owner   | Отделна DB роля course_migrator; application role няма DDL права.                                        |
| Application role  | course_app: SELECT/INSERT/UPDATE/DELETE само където contract го допуска; audit_events без UPDATE/DELETE. |

## **2.2 SQL type policy**

| **Domain value**     | **PostgreSQL type**    | **Правило**                                                                          |
|----------------------|------------------------|--------------------------------------------------------------------------------------|
| IDs                  | uuid                   | Никога business code като PK.                                                        |
| Date-time            | timestamptz            | UTC в DB; timezone-aware API.                                                        |
| Business date        | date                   | Падеж, service period, issue date.                                                   |
| Money                | numeric(18,2)          | Никога float/double.                                                                 |
| Rates                | numeric(10,6)          | Само когато са materialized; authoritative legal rates идват от LegalRuleSet.        |
| Currency             | char(3)                | ISO 4217; uppercase CHECK.                                                           |
| Status/type          | varchar(32/64) + CHECK | Не използваме PostgreSQL native ENUM във v1, за да запазим migrations по-гъвкави.    |
| Long text            | text                   | Бележки/адреси.                                                                      |
| Structured snapshot  | jsonb                  | Само versioned payloads/config; searchable first-class fields не се скриват в JSONB. |
| Encrypted secret/PII | bytea                  | Application-level envelope encryption; ключовете не са в DB.                         |
| Fingerprint/checksum | char(64)               | Hex SHA-256/HMAC-SHA-256.                                                            |

## **2.3 Technical column mixins**

| **Категория**       | **Колони**                                                                                                             |
|---------------------|------------------------------------------------------------------------------------------------------------------------|
| Mutable root/master | id, created_at, created_by, updated_at, updated_by, lock_version.                                                      |
| Versioned snapshot  | id, version_no, created_at/by; finalized/locked_at при приложимост; correction = new version.                          |
| Append-only fact    | id, created_at/by; няма business UPDATE/DELETE на фактическите стойности.                                              |
| Workflow entity     | status + lock_version; status се сменя само от domain command.                                                         |
| Company-scoped root | company_id required. Child rows наследяват scope чрез FK към root и не дублират company_id без query/security причина. |

## **2.4 Encryption и fingerprints**

ЕГН/ЛНЧ, пълни IBAN-и и други high-sensitive стойности се криптират в application layer преди INSERT. BYTEA съдържа versioned envelope с key identifier/nonce/ciphertext. За equality/duplicate lookup се пази отделен HMAC fingerprint; за UI се пази last4. Encryption keys и HMAC keys са извън PostgreSQL.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>personal_id_encrypted BYTEA NOT NULL<br />
personal_id_fingerprint CHAR(64) NOT NULL<br />
personal_id_last4 CHAR(4) NULL<br />
-- UNIQUE(company_id, personal_id_fingerprint)</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **2.5 Status representation**

Status values са application constants (Django `TextChoices`) + DB CHECK constraint (`CheckConstraint`). Това дава DB защита срещу невалидна стойност, но избягва трудните ALTER TYPE операции на native PostgreSQL ENUM. Добавяне на нов status = код + Django migration, която обновява CHECK constraint.

# **3. Table catalog и модулно ownership**

| **Модул**         | **Таблици**                                                                                                                                                                  |
|-------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Core / Auth       | companies, users, roles, permissions, user_roles, role_permissions, business_counters (+ Django-managed django_session)                                                       |
| Courses / Banking | courses, bank_accounts, bank_import_batches, bank_transactions                                                                                                               |
| Process B         | trainers, trainer_assignments, trainer_contracts, insurance_declarations, insurance_month_statuses, trainer_tax_instructions, acceptances, fee_calculations, trainer_payouts |
| Process A         | participants, payers, enrollments, payment_plans, installments, payment_allocations, enrollment_cancellations, refunds, sales_documents                                      |
| Documents / Rules | stored_files, document_templates, generated_documents, legal_rule_sets                                                                                                       |
| Compliance        | compliance_batches, compliance_batch_items                                                                                                                                   |
| Process C         | reporting_periods, accounting_export_profiles, accounting_export_runs, accounting_export_lines, reconciliation_issues                                                        |
| Shared runtime    | idempotency_records, background_jobs, outbox_events, audit_events                                                                                                            |

# **4. Core, users и RBAC**

## **4.1 app.companies**

Юридическото лице и коренът на company scope.

> **Добавено 2026-10-24 (migration core 0005):** `representative_name`, `representative_title`, `signing_place`, `notification_email` (nullable) — кой подписва документите от името на фирмата и къде (договор 01, протокол 03). Въвеждат се в приложението (`PATCH /company`, `SETTINGS_WRITE`).

| **Колона**         | **SQL тип**  | **NULL?** | **Правило / значение** |
|--------------------|--------------|-----------|------------------------|
| id                 | uuid         | Не        | PK                     |
| legal_name         | varchar(255) | Не        | Официално наименование |
| eik                | varchar(32)  | Не        | Фирмен идентификатор   |
| registered_address | text         | Не        | Официален адрес        |
| default_currency   | char(3)      | Не        | ISO currency           |
| status             | varchar(32)  | Не        | ACTIVE / INACTIVE      |
| created_at         | timestamptz  | Не        | UTC                    |
| updated_at         | timestamptz  | Да        | При промяна            |
| lock_version       | integer      | Не        | default 1              |

### **Constraints**

- UNIQUE(eik).

- CHECK(default_currency = upper(default_currency) AND length(default_currency)=3).

- CHECK(status IN ('ACTIVE','INACTIVE')).

> **2026-10-30 (migration core 0006, ADR-0002):** `trainer_fee_percent numeric(5,2) NOT NULL DEFAULT 50`, CHECK 0 ≤ x ≤ 100 — делът на обучителите от получените плащания по курс. Настройка на фирмата (`PATCH /company`, `SETTINGS_WRITE`), не стойност в кода.

## **4.2 app.users**

Вътрешни служебни потребители. В v1 всеки User принадлежи на точно една Company. Реализира се като custom Django user model (`AbstractBaseUser`, без `PermissionsMixin`); RBAC е custom по §4.4, не Django Group/Permission.

| **Колона**   | **SQL тип**  | **NULL?** | **Правило / значение**        |
|--------------|--------------|-----------|-------------------------------|
| id           | uuid         | Не        | PK                            |
| company_id   | uuid         | Не        | FK companies                  |
| email        | varchar(254) | Не        | Login identifier              |
| full_name    | varchar(255) | Не        | Audit/UI                      |
| auth_subject | varchar(255) | Да        | OIDC subject, ако се използва |
| password            | varchar(128) | Не        | Django password hash (Argon2id първи в PASSWORD_HASHERS); unusable password при OIDC-only |
| last_login          | timestamptz  | Да        | Django built-in                                                                          |
| password_changed_at | timestamptz  | Да        | UTC                                                                                      |
| failed_attempts     | integer      | Не        | default 0; local auth throttling                                                         |
| locked_until        | timestamptz  | Да        | Local auth throttling                                                                    |
| session_valid_after | timestamptz  | Да        | Sessions с login_at преди тази стойност са невалидни (revoke)                            |
| status       | varchar(32)  | Не        | ACTIVE / LOCKED / DISABLED    |
| created_at   | timestamptz  | Не        | UTC                           |
| updated_at   | timestamptz  | Да        | UTC                           |
| lock_version | integer      | Не        | default 1                     |

### **Constraints**

- FK company_id → companies ON DELETE RESTRICT.

- CHECK(status IN (ACTIVE, LOCKED, DISABLED)).

- CHECK(failed_attempts \>= 0).

- Case-insensitive uniqueness чрез UNIQUE INDEX on (company_id, lower(email)).

### **Indexes**

- ix_users\_\_company_status(company_id,status).

## **4.3 Authentication (Django built-in)**

Authentication използва Django built-in auth: custom user model върху `app.users` (§4.2) и `django.contrib.sessions`. Няма отделни таблици `user_credentials` и `user_sessions` (вж. ADR-0001).

| **Аспект**       | **Решение**                                                                                              |
|------------------|----------------------------------------------------------------------------------------------------------|
| Password hashing | Argon2id като първи в `PASSWORD_HASHERS` (изисква `argon2-cffi`); никога plaintext.                      |
| Login throttling | `failed_attempts` / `locked_until` в `app.users`; логиката е в auth service, не във view.                |
| Password change  | Смяната на парола инвалидира съществуващите sessions (Django session auth hash).                         |
| OIDC-only        | Ако production избере OIDC-only, `password` е unusable password, без промяна на business modules.        |

## **4.4 app.roles / permissions / user_roles / role_permissions**

RBAC: role е пакет; permission е реалната authorization единица.

| **Колона**                     | **SQL тип** | **NULL?** | **Правило / значение**                |
|--------------------------------|-------------|-----------|---------------------------------------|
| roles.id                       | uuid        | Не        | PK                                    |
| roles.code                     | varchar(64) | Не        | ADMIN / ACCOUNTANT / future           |
| permissions.id                 | uuid        | Не        | PK                                    |
| permissions.code               | varchar(96) | Не        | COURSE_READ, CALCULATION_APPROVE, ... |
| user_roles.user_id             | uuid        | Не        | FK users                              |
| user_roles.role_id             | uuid        | Не        | FK roles                              |
| role_permissions.role_id       | uuid        | Не        | FK roles                              |
| role_permissions.permission_id | uuid        | Не        | FK permissions                        |

### **Constraints**

- UNIQUE roles.code; UNIQUE permissions.code.

- PK/UNIQUE(user_id,role_id) and (role_id,permission_id).

- Join tables ON DELETE CASCADE from parent role/user.

## **4.5 Sessions (django.contrib.sessions)**

Server-managed browser sessions се съхраняват от Django в `django_session` (DB-backed, в schema `app`).

| **Колона**   | **SQL тип**  | **Правило / значение**                                                  |
|--------------|--------------|-------------------------------------------------------------------------|
| session_key  | varchar(40)  | PK; стойността на cookie                                                |
| session_data | text         | Подписан payload: `_auth_user_id`, `login_at`                           |
| expire_date  | timestamptz  | Absolute expiry; индексиран от Django                                   |

### **Правила**

- Idle и absolute expiration: `SESSION_COOKIE_AGE`, `SESSION_SAVE_EVERY_REQUEST` и проверка на `login_at` в auth слоя.

- Logout = `session.flush()`.

- Disabled/LOCKED user: auth backend отказва достъп на всяка заявка (проверка на `users.status`).

- Revoke на всички sessions на user: `users.session_valid_after = now()`; auth слоят отхвърля session с `login_at` преди тази стойност.

- Session cookie: Secure, HttpOnly, SameSite=Lax/Strict (`SESSION_COOKIE_*`); CSRF middleware е активен за state-changing requests.

- Cookie съдържа session key, а не hash на token (delta спрямо предишния дизайн, ADR-0001); риск се ограничава чрез DB grants и кратък session lifetime.

## **4.6 app.business_counters**

Concurrency-safe human-readable numbering (Course, Trainer, Assignment, Enrollment, SalesDocument).

| **Колона**  | **SQL тип** | **NULL?** | **Правило / значение**                |
|-------------|-------------|-----------|---------------------------------------|
| company_id  | uuid        | Не        | FK companies                          |
| counter_key | varchar(96) | Не        | Напр. COURSE:2026, SALES_INVOICE:2026 |
| next_value  | bigint      | Не        | Следващ номер                         |
| updated_at  | timestamptz | Не        | UTC                                   |

### **Constraints**

- PRIMARY KEY(company_id,counter_key).

- CHECK(next_value \> 0).

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Implementation note<br />
</strong>Allocation на номер се прави в кратка DB transaction с SELECT ... FOR UPDATE. Номерът не се „връща“ при rollback на бизнес процес, ако вече е публикуван извън системата.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **5. Courses и shared banking**

## **5.1 app.courses**

Централен обект, който свързва Enrollment и TrainerAssignment.

| **Колона**     | **SQL тип**      | **NULL?** | **Правило / значение**                         |
|----------------|------------------|-----------|------------------------------------------------|
| id             | uuid             | Не        | PK                                             |
| company_id     | uuid             | Не        | FK companies                                   |
| code           | varchar(32)      | Не        | Immutable human code                           |
| catalog_code   | varchar(32)      | Да        | School's course ID, e.g. 01-PYTHON; not unique |
| name           | varchar(255)     | Не        | Наименование                                   |
| start_date     | date             | Не        | Начало                                         |
| end_date       | date             | Не        | Край                                           |
| standard_price | numeric(18,2)    | Да        | Default price only                             |
| currency       | char(3)          | Не        | ISO currency                                   |
| status         | varchar(32)      | Не        | DRAFT/OPEN/ACTIVE/COMPLETED/CANCELLED/ARCHIVED |
| notes          | text             | Да        | Internal                                       |
| created_at/by  | timestamp + uuid | Не        | Technical                                      |
| updated_at/by  | timestamp + uuid | Да        | Technical                                      |
| lock_version   | integer          | Не        | default 1                                      |

### **Constraints**

- UNIQUE(company_id,code).

- CHECK(end_date \>= start_date).

- CHECK(standard_price IS NULL OR standard_price \>= 0).

### **Indexes**

- ix_courses\_\_company_status(company_id,status).

- ix_courses\_\_dates(start_date,end_date).

## **5.2 app.bank_accounts**

Фирмени банкови сметки.

| **Колона**       | **SQL тип**      | **NULL?** | **Правило / значение** |
|------------------|------------------|-----------|------------------------|
| id               | uuid             | Не        | PK                     |
| company_id       | uuid             | Не        | FK companies           |
| iban_encrypted   | bytea            | Не        | Encrypted              |
| iban_fingerprint | char(64)         | Не        | HMAC lookup            |
| iban_last4       | char(4)          | Не        | Masked UI              |
| bank_name        | varchar(255)     | Да        | Info                   |
| currency         | char(3)          | Не        | ISO                    |
| status           | varchar(32)      | Не        | ACTIVE / INACTIVE      |
| created_at/by    | timestamp + uuid | Не        | Technical              |
| updated_at/by    | timestamp + uuid | Да        | Technical              |

### **Constraints**

- UNIQUE(company_id,iban_fingerprint).

- CHECK(length(iban_last4)=4).

## **5.3 app.bank_import_batches**

Един import attempt/file batch.

| **Колона**      | **SQL тип**  | **NULL?** | **Правило / значение**     |
|-----------------|--------------|-----------|----------------------------|
| id              | uuid         | Не        | PK                         |
| bank_account_id | uuid         | Не        | FK bank_accounts           |
| source_filename | varchar(255) | Не        | Sanitized display filename |
| source_checksum | char(64)     | Не        | SHA-256                    |
| imported_at     | timestamptz  | Не        | UTC                        |
| imported_by     | uuid         | Не        | FK users                   |
| row_count       | integer      | Не        | \>=0                       |
| status          | varchar(32)  | Не        | IMPORTED/PARTIAL/REJECTED  |
| error_summary   | text         | Да        | No PII/secrets             |

### **Constraints**

- UNIQUE(bank_account_id,source_checksum).

- CHECK(row_count \>= 0).

## **5.4 app.bank_transactions**

Нормализиран факт от банково извлечение; общ за Process A и B.

| **Колона**                  | **SQL тип**   | **NULL?** | **Правило / значение**            |
|-----------------------------|---------------|-----------|-----------------------------------|
| id                          | uuid          | Не        | PK                                |
| bank_account_id             | uuid          | Не        | FK bank_accounts                  |
| import_batch_id             | uuid          | Да        | FK bank_import_batches            |
| fingerprint                 | char(64)      | Не        | Idempotency fingerprint           |
| external_transaction_id     | varchar(255)  | Да        | Bank ID                           |
| direction                   | varchar(8)    | Не        | IN / OUT                          |
| booking_date                | date          | Не        | Booked date                       |
| value_date                  | date          | Да        | Value date                        |
| amount                      | numeric(18,2) | Не        | Positive absolute amount          |
| currency                    | char(3)       | Не        | ISO                               |
| counterparty_name           | varchar(255)  | Да        | Normalized                        |
| counterparty_iban_encrypted | bytea         | Да        | Encrypted                         |
| counterparty_iban_last4     | char(4)       | Да        | Masked                            |
| payment_reference           | text          | Да        | Purpose/reference                 |
| reconciliation_status       | varchar(32)   | Не        | UNMATCHED/PARTIAL/MATCHED/IGNORED |
| created_at                  | timestamptz   | Не        | Import time                       |

### **Constraints**

- UNIQUE(bank_account_id,fingerprint).

- CHECK(amount \> 0).

- CHECK(direction IN (IN,OUT)).

### **Indexes**

- ix_bank_transactions\_\_account_booking(bank_account_id,booking_date).

- ix_bank_transactions\_\_reconciliation(reconciliation_status,booking_date).

- Optional index external_transaction_id when bank supplies stable IDs.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Implementation note<br />
</strong>Amount/date/reference facts не се редактират след import. Mutable е само reconciliation workflow metadata чрез domain service.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **6. Process B — обучители, договори, калкулации и payout**

## **6.1 app.trainers**

Master профил на обучител, scoped към Company.

> **Proof of concept (2026-10-24, migration trainers 0004, ADR-0001 решение 5):** ЕГН/ЛНЧ и IBAN се пазят **без криптиране** в `personal_id_type` (EGN/LNCH), `personal_id` (10 цифри) и `payout_iban` (компактен, главни букви), вместо `*_encrypted`/`*_fingerprint`/`*_last4`. Дубликатите се проверяват с partial UNIQUE(company_id, personal_id). Задължителни са при създаване (контролна цифра на ЕГН/ЛНЧ, mod-97 на IBAN); nullable са само заради обучителите отпреди 2026-10-24, за които договор не може да се подготви без тях. API-то връща само маскирани стойности; пълните се четат единствено от контекста на документите (договор 01, декларация 02), а всяко изтегляне се одитира (`DOCUMENT_DOWNLOADED`). Преди реални лични данни в споделена или продукционна среда — криптиране по spec 09 §7.

| **Колона**              | **SQL тип**      | **NULL?** | **Правило / значение**          |
|-------------------------|------------------|-----------|---------------------------------|
| id                      | uuid             | Не        | PK                              |
| company_id              | uuid             | Не        | FK companies                    |
| code                    | varchar(32)      | Не        | Immutable human code            |
| first_name              | varchar(100)     | Не        |                                 |
| middle_name             | varchar(100)     | Да        |                                 |
| last_name               | varchar(100)     | Не        |                                 |
| personal_id_encrypted   | bytea            | Не        | High-sensitive                  |
| personal_id_fingerprint | char(64)         | Не        | Duplicate detection             |
| personal_id_last4       | char(4)          | Да        | Masked UI                       |
| address                 | text             | Не        | Contract data                   |
| email                   | varchar(254)     | Да        |                                 |
| phone                   | varchar(32)      | Да        |                                 |
| payout_iban_encrypted   | bytea            | Не        | Current default for new payouts |
| payout_iban_last4       | char(4)          | Не        |                                 |
| status                  | varchar(32)      | Не        | ACTIVE/INACTIVE/ARCHIVED        |
| created_at/by           | timestamp + uuid | Не        |                                 |
| updated_at/by           | timestamp + uuid | Да        |                                 |
| lock_version            | integer          | Не        | default 1                       |

### **Constraints**

- UNIQUE(company_id,code).

- UNIQUE(company_id,personal_id_fingerprint).

### **Indexes**

- ix_trainers\_\_company_status(company_id,status).

- ix_trainers\_\_name(company_id,last_name,first_name).

## **6.2 app.trainer_assignments**

Aggregate root и state machine за Process B.

| **Колона**         | **SQL тип**      | **NULL?** | **Правило / значение**                                                                                         |
|--------------------|------------------|-----------|----------------------------------------------------------------------------------------------------------------|
| id                 | uuid             | Не        | PK                                                                                                             |
| code               | varchar(32)      | Не        | Human code                                                                                                     |
| trainer_id         | uuid             | Не        | FK trainers                                                                                                    |
| course_id          | uuid             | Не        | FK courses                                                                                                     |
| assignment_label   | varchar(255)     | Да        | Optional                                                                                                       |
| service_start_date | date             | Не        |                                                                                                                |
| service_end_date   | date             | Не        |                                                                                                                |
| status             | varchar(32)      | Не        | DRAFT/CONTRACT_READY/CONTRACTED/ACTIVE/COMPLETED/ACCEPTED/CALCULATED/READY_FOR_PAYMENT/PAID/REPORTED/CANCELLED |
| completed_at       | timestamptz      | Да        |                                                                                                                |
| notes              | text             | Да        |                                                                                                                |
| created_at/by      | timestamp + uuid | Не        |                                                                                                                |
| updated_at/by      | timestamp + uuid | Да        |                                                                                                                |
| lock_version       | integer          | Не        | default 1                                                                                                      |

### **Constraints**

- UNIQUE(code) в v1 или UNIQUE(company scope, code) чрез join invariant; implementation предпочита explicit company_id ако performance/security изиска.

- CHECK(service_end_date \>= service_start_date).

### **Indexes**

- ix_trainer_assignments\_\_trainer_status(trainer_id,status).

- ix_trainer_assignments\_\_course_status(course_id,status).

> **Implementation (2026-10-14, migration trainers 0002):** с explicit `company_id` и UNIQUE(company_id, code); partial UNIQUE(trainer_id, course_id) WHERE status <> 'CANCELLED' (една жива задача на двойка, 409 DUPLICATE_ACTIVE_ASSIGNMENT). Индексите са `ix_tr_assign__trainer_status` и `ix_tr_assign__course_status` (Django ограничава имената до 30 символа).
>
> **2026-10-30 (migration trainers 0006, ADR-0002):** `fee_share_percent numeric(5,2) NOT NULL DEFAULT 100`, CHECK 0 < x ≤ 100 — делът на обучителя от хонорара на обучителите по курса. Сборът на живите възлагания по курс трябва да е 100, преди хонорарът да се изчисли (проверява се в командата, не с constraint).

## **6.3 app.trainer_contracts**

Версионирани договорни snapshots.

> **Proof of concept (2026-10-14, migration trainers 0002):** само версия 1, въведена ръчно (gross_fee, payment_due_days) и отбелязана като подписана с дата; без генериран документ и без анекси. `contract_number` = кодът на възлагането + "/" + version_no (напр. TAS-2026-0001/1). При анулиране на възлагането DRAFT договор става CANCELLED, SIGNED — TERMINATED. `signed_at` се записва като полунощ в бизнес часовата зона на избраната дата; API-то връща и `signed_on` (дата).

| **Колона**             | **SQL тип**      | **NULL?** | **Правило / значение**                       |
|------------------------|------------------|-----------|----------------------------------------------|
| id                     | uuid             | Не        | PK                                           |
| assignment_id          | uuid             | Не        | FK trainer_assignments                       |
| contract_number        | varchar(64)      | Не        | Business number                              |
| version_no             | integer          | Не        | \>=1                                         |
| status                 | varchar(32)      | Не        | DRAFT/SIGNED/SUPERSEDED/TERMINATED/CANCELLED |
| gross_fee              | numeric(18,2)    | Не        | \>=0                                         |
| currency               | char(3)          | Не        | ISO                                          |
| effective_from         | date             | Не        |                                              |
| effective_to           | date             | Не        |                                              |
| payment_event          | varchar(32)      | Не        | AFTER_ACCEPTANCE in MVP                      |
| payment_due_days       | integer          | Не        | \>=0                                         |
| signed_at              | timestamptz      | Да        |                                              |
| supersedes_contract_id | uuid             | Да        | Self FK                                      |
| terms_snapshot         | jsonb            | Не        | Canonical snapshot                           |
| locked_at              | timestamptz      | Да        |                                              |
| created_at/by          | timestamp + uuid | Не        |                                              |

### **Constraints**

- UNIQUE(assignment_id,version_no).

- CHECK(effective_to \>= effective_from).

- CHECK(gross_fee \>= 0 AND payment_due_days \>= 0).

- Partial UNIQUE(assignment_id) WHERE status='SIGNED'.

### **Indexes**

- ix_trainer_contracts\_\_assignment_status(assignment_id,status).

## **6.4 app.insurance_declarations**

Версионирана декларация за осигурителен статус.

| **Колона**    | **SQL тип**      | **NULL?** | **Правило / значение**     |
|---------------|------------------|-----------|----------------------------|
| id            | uuid             | Не        | PK                         |
| assignment_id | uuid             | Не        | FK trainer_assignments     |
| version_no    | integer          | Не        | \>=1                       |
| status        | varchar(32)      | Не        | DRAFT/CONFIRMED/SUPERSEDED |
| declared_at   | date             | Да        | Required when CONFIRMED    |
| created_at/by | timestamp + uuid | Не        |                            |
| locked_at     | timestamptz      | Да        | After confirm              |

### **Constraints**

- UNIQUE(assignment_id,version_no).

- Partial UNIQUE(assignment_id) WHERE status='CONFIRMED'.

## **6.5 app.insurance_month_statuses**

Месечни facts към конкретна InsuranceDeclaration.

> **Implementation (2026-10-21, migration trainers 0003), агреирано отклонение:**
> - Въпросите, които образец 02 задава веднъж (самоосигуряващо се лице + основание + в сила от, пенсия + дата + избор за ДОО, авансов данък за IV тримесечие, намалена работоспособност ≥50%), се пазят в `insurance_declarations`. При confirm `self_insured`, `pensioner` и `pensioner_insurance_opt_in` се копират във всеки месечен ред, за да остане моделът от 6.5 верен. Q4 изборът е тук, докато не се въведе `trainer_tax_instructions` (6.6).
> - **2026-10-29 (migration trainers 0005):** `pensioner` и `reduced_work_capacity` вече не се питат; при създаване са `false`, а съществуващите NULL станаха `false`. Не блокират потвърждаването.
> - `insurance_declarations` има още `declared_place`, `updated_at/by` и partial UNIQUE(assignment_id) WHERE status='DRAFT' (една чернова наведнъж); CHECK: CONFIRMED ⇒ `declared_at` NOT NULL.
> - В `insurance_month_statuses` колоните `insured_on_other_ground` и `other_income_known` са nullable: NULL = „неотговорено“ в чернова (no guessing, spec 03 §8.2); confirm изисква отговор. Добавена е `other_ground_basis` (колона „Основание“ от образеца).

| **Колона**                  | **SQL тип**   | **NULL?** | **Правило / значение**    |
|-----------------------------|---------------|-----------|---------------------------|
| id                          | uuid          | Не        | PK                        |
| declaration_id              | uuid          | Не        | FK insurance_declarations |
| period_month                | date          | Не        | Първи ден на месеца       |
| insured_on_other_ground     | boolean       | Не        |                           |
| other_income_known          | boolean       | Не        | Distinguish 0 vs unknown  |
| other_insurable_income      | numeric(18,2) | Да        |                           |
| max_income_declared_reached | boolean       | Да        |                           |
| self_insured                | boolean       | Да        |                           |
| pensioner                   | boolean       | Да        | Process B delta           |
| pensioner_insurance_opt_in  | boolean       | Да        | Process B delta           |
| notes                       | text          | Да        | Internal                  |

### **Constraints**

- UNIQUE(declaration_id,period_month).

- CHECK(date_trunc('month',period_month)::date = period_month).

- CHECK(other_insurable_income IS NULL OR other_insurable_income \>= 0).

## **6.6 app.trainer_tax_instructions**

Process B delta: versioned tax/withholding declarations separated from insurance facts.

| **Колона**               | **SQL тип**      | **NULL?** | **Правило / значение**           |
|--------------------------|------------------|-----------|----------------------------------|
| id                       | uuid             | Не        | PK                               |
| assignment_id            | uuid             | Не        | FK trainer_assignments           |
| version_no               | integer          | Не        | \>=1                             |
| status                   | varchar(32)      | Не        | DRAFT/CONFIRMED/SUPERSEDED       |
| self_insured_declared    | boolean          | Не        | Declared tax workflow fact       |
| q4_withholding_requested | boolean          | Не        | Choice when applicable           |
| declared_at              | date             | Да        | Required when CONFIRMED          |
| source_document_id       | uuid             | Да        | FK generated_documents; nullable |
| notes                    | text             | Да        |                                  |
| created_at/by            | timestamp + uuid | Не        |                                  |

### **Constraints**

- UNIQUE(assignment_id,version_no).

- Partial UNIQUE(assignment_id) WHERE status='CONFIRMED'.

## **6.7 app.acceptances**

Versioned acceptance of completed work.

| **Колона**               | **SQL тип**      | **NULL?** | **Правило / значение**                                   |
|--------------------------|------------------|-----------|----------------------------------------------------------|
| id                       | uuid             | Не        | PK                                                       |
| assignment_id            | uuid             | Не        | FK trainer_assignments                                   |
| version_no               | integer          | Не        | \>=1                                                     |
| status                   | varchar(40)      | Не        | DRAFT/ACCEPTED/ACCEPTED_WITH_REMARKS/REJECTED/SUPERSEDED |
| acceptance_date          | date             | Да        | Required for finalized acceptance                        |
| remarks                  | text             | Да        |                                                          |
| accepted_by              | uuid             | Да        | FK users                                                 |
| locked_at                | timestamptz      | Да        |                                                          |
| supersedes_acceptance_id | uuid             | Да        | Self FK                                                  |
| created_at/by            | timestamp + uuid | Не        |                                                          |

### **Constraints**

- UNIQUE(assignment_id,version_no).

- Partial UNIQUE(assignment_id) WHERE status IN ('ACCEPTED','ACCEPTED_WITH_REMARKS').

> **Built 2026-10-30 (migration trainers 0006, ADR-0002):** also `delivered_volume` and `activities` (text, the
> protocol's "what was delivered"), one DRAFT at a time (partial UNIQUE), and `acceptance_date` required once
> finalized. REJECTED keeps the assignment COMPLETED; a new version starts after it.

## **6.8 app.fee_calculations**

Versioned calculation snapshot. APPROVED row is immutable.

| **Колона**               | **SQL тип**      | **NULL?** | **Правило / значение**                   |
|--------------------------|------------------|-----------|------------------------------------------|
| id                       | uuid             | Не        | PK                                       |
| assignment_id            | uuid             | Не        | FK trainer_assignments                   |
| version_no               | integer          | Не        | \>=1                                     |
| contract_id              | uuid             | Не        | FK trainer_contracts                     |
| insurance_declaration_id | uuid             | Не        | FK insurance_declarations                |
| tax_instruction_id       | uuid             | Да        | FK trainer_tax_instructions              |
| rule_set_id              | uuid             | Не        | FK legal_rule_sets                       |
| status                   | varchar(32)      | Не        | DRAFT/APPROVED/SUPERSEDED/VOID           |
| currency                 | char(3)          | Не        |                                          |
| gross_amount             | numeric(18,2)    | Не        |                                          |
| recognized_expenses      | numeric(18,2)    | Не        |                                          |
| insurable_base           | numeric(18,2)    | Не        |                                          |
| employee_contributions   | numeric(18,2)    | Не        |                                          |
| employer_contributions   | numeric(18,2)    | Не        |                                          |
| tax_base                 | numeric(18,2)    | Не        |                                          |
| withheld_tax             | numeric(18,2)    | Не        |                                          |
| net_amount               | numeric(18,2)    | Не        |                                          |
| employer_total_cost      | numeric(18,2)    | Не        |                                          |
| details_snapshot         | jsonb            | Не        | Inputs + month details + formula outputs |
| calculated_at/by         | timestamp + uuid | Не        |                                          |
| approved_at/by           | timestamp + uuid | Да        |                                          |
| locked_at                | timestamptz      | Да        |                                          |

### **Constraints**

- UNIQUE(assignment_id,version_no).

- CHECK(all monetary result columns \>= 0 where semantically applicable).

- Partial UNIQUE(assignment_id) WHERE status='APPROVED'.

### **Indexes**

- ix_fee_calculations\_\_assignment_status(assignment_id,status).

- ix_fee_calculations\_\_rule_set(rule_set_id).

> **Built 2026-10-30 (migration trainers 0006, ADR-0002), gross only:** the calculation comes before the
> contract, so there is no `contract_id`; instead `trainer_contracts.fee_calculation_id` points to the approved
> calculation. Added: `revenue_received`, `fee_percent`, `share_percent`, `suggested_gross`, `override_reason`
> (CHECK: gross = suggested or a reason), one DRAFT at a time. `gross_amount` is stored; the net columns
> (`recognized_expenses` … `employer_total_cost`) and `rule_set_id` are added with the net calculation (#14).
> A new draft sets the previous draft to VOID.
>
> **2026-11-03 (migration trainers 0007, ADR-0003):** the net columns are added, nullable (gross-only rows
> from before stay valid): `recognized_expenses`, `insurable_base`, `employee_contributions`,
> `employer_contributions`, `tax_base`, `withheld_tax`, `net_amount`, `employer_total_cost`, plus
> `planned_payment_date`, `allocation_policy` (LAST_MONTH / ACCOUNTANT_MANUAL; EQUAL_MONTH on rows from before 2026-11-05), `allocation_reason` and
> `tax_rule_set_id` (FK legal_rule_sets). Per-month rule pins and components: `details_snapshot.net`.
> `trainers.birth_date` (nullable) is added for an ЛНЧ; an ЕГН holds the birth date.
>
> **2026-11-12 (migration trainers 0008, ADR-0004):** paid and reported are marked by hand, without the
> `trainer_payouts` table for the MVP: `trainer_assignments.paid_on` (date) and `reported_at` (timestamptz),
> nullable; `ck_trainer_assignments__paid_on_set` (PAID / REPORTED ⇒ paid_on), `ck_trainer_assignments__reported_at_set`
> (REPORTED ⇒ reported_at), partial index `ix_tr_assign__paid_on`. READY_FOR_PAYMENT is not used.

## **6.9 app.trainer_payouts**

Едно логическо плащане по approved calculation в MVP.

| **Колона**                 | **SQL тип**      | **NULL?** | **Правило / значение**                 |
|----------------------------|------------------|-----------|----------------------------------------|
| id                         | uuid             | Не        | PK                                     |
| assignment_id              | uuid             | Не        | FK trainer_assignments                 |
| fee_calculation_id         | uuid             | Не        | FK fee_calculations                    |
| amount                     | numeric(18,2)    | Не        | Expected = net_amount                  |
| currency                   | char(3)          | Не        |                                        |
| destination_iban_encrypted | bytea            | Не        | Snapshot                               |
| destination_iban_last4     | char(4)          | Не        |                                        |
| due_date                   | date             | Не        |                                        |
| status                     | varchar(32)      | Не        | PLANNED/APPROVED/PAID/FAILED/CANCELLED |
| approved_at/by             | timestamp + uuid | Да        |                                        |
| bank_transaction_id        | uuid             | Да        | FK bank_transactions; outgoing         |
| paid_at                    | timestamptz      | Да        |                                        |
| created_at/by              | timestamp + uuid | Не        |                                        |
| updated_at/by              | timestamp + uuid | Да        |                                        |
| lock_version               | integer          | Не        | default 1                              |

### **Constraints**

- UNIQUE(assignment_id).

- UNIQUE(fee_calculation_id).

- Partial UNIQUE(bank_transaction_id) WHERE bank_transaction_id IS NOT NULL.

- CHECK(amount \> 0).

### **Indexes**

- ix_trainer_payouts\_\_status_due(status,due_date).

# **7. Process A — курсисти, plans, allocations, cancellation и refunds**

## **7.1 app.participants**

Минимален профил на курсист, scoped към Company. Без login и без ЕГН в baseline.

| **Колона**    | **SQL тип**      | **NULL?** | **Правило / значение** |
|---------------|------------------|-----------|------------------------|
| id            | uuid             | Не        | PK                     |
| company_id    | uuid             | Не        | FK companies           |
| code          | varchar(32)      | Не        | Human code             |
| first_name    | varchar(100)     | Не        |                        |
| last_name     | varchar(100)     | Не        |                        |
| email         | varchar(254)     | Да        |                        |
| phone         | varchar(32)      | Да        |                        |
| status        | varchar(32)      | Не        | ACTIVE/ARCHIVED        |
| created_at/by | timestamp + uuid | Не        |                        |
| updated_at/by | timestamp + uuid | Да        |                        |

### **Constraints**

- UNIQUE(company_id,code).

### **Indexes**

- ix_participants\_\_company_name(company_id,last_name,first_name).

## **7.2 app.payers**

Външен платец при payer_mode=EXTERNAL.

| **Колона**         | **SQL тип**      | **NULL?** | **Правило / значение** |
|--------------------|------------------|-----------|------------------------|
| id                 | uuid             | Не        | PK                     |
| company_id         | uuid             | Не        | FK companies           |
| type               | varchar(32)      | Не        | PERSON/ORGANIZATION    |
| display_name       | varchar(255)     | Не        |                        |
| company_identifier | varchar(32)      | Да        | ЕИК при организация    |
| billing_address    | text             | Да        | Only if needed         |
| email              | varchar(254)     | Да        |                        |
| phone              | varchar(32)      | Да        |                        |
| status             | varchar(32)      | Не        | ACTIVE/ARCHIVED        |
| created_at/by      | timestamp + uuid | Не        |                        |
| updated_at/by      | timestamp + uuid | Да        |                        |

### **Constraints**

- CHECK(type IN ('PERSON','ORGANIZATION')).

- Partial unique company identifier may be added: UNIQUE(company_id,company_identifier) WHERE company_identifier IS NOT NULL.

## **7.3 app.enrollments**

Financial aggregate root за един Participant в един Course.

| **Колона**          | **SQL тип**      | **NULL?** | **Правило / значение**                               |
|---------------------|------------------|-----------|------------------------------------------------------|
| id                  | uuid             | Не        | PK                                                   |
| company_id          | uuid             | Не        | FK companies (added 2026-10-11: codes are per company) |
| code                | varchar(32)      | Не        | Human code                                           |
| course_id           | uuid             | Не        | FK courses                                           |
| participant_id      | uuid             | Не        | FK participants                                      |
| payer_mode          | varchar(16)      | Не        | SELF/EXTERNAL                                        |
| payer_id            | uuid             | Да        | FK payers                                            |
| list_price_snapshot | numeric(18,2)    | Не        | \>=0                                                 |
| discount_amount     | numeric(18,2)    | Не        | \>=0 default 0                                       |
| agreed_price        | numeric(18,2)    | Не        | \>=0 authoritative                                   |
| currency            | char(3)          | Не        |                                                      |
| invoice_requested   | boolean          | Не        | default false                                        |
| registered_at       | timestamptz      | Не        |                                                      |
| status              | varchar(32)      | Не        | DRAFT/ACTIVE/CANCELLED/CLOSED                        |
| cancellation_reason | text             | Да        | Legacy/display; settlement is EnrollmentCancellation |
| created_at/by       | timestamp + uuid | Не        |                                                      |
| updated_at/by       | timestamp + uuid | Да        |                                                      |
| lock_version        | integer          | Не        | default 1                                            |

### **Constraints**

- UNIQUE(company_id,code).

- UNIQUE(course_id,participant_id) WHERE status <> CANCELLED (added 2026-10-11).

- CHECK(discount_amount \>= 0 AND list_price_snapshot \>= 0 AND agreed_price \>= 0).

- CHECK(payer_mode='EXTERNAL' AND payer_id IS NOT NULL OR payer_mode='SELF' AND payer_id IS NULL).

### **Indexes**

- ix_enrollments\_\_course_status(course_id,status).

- ix_enrollments\_\_participant(participant_id).

## **7.4 app.payment_plans / installments**

Един payment plan на Enrollment, с 1..N вноски.

| **Колона**                  | **SQL тип**   | **NULL?** | **Правило / значение**             |
|-----------------------------|---------------|-----------|------------------------------------|
| payment_plans.id            | uuid          | Не        | PK                                 |
| payment_plans.enrollment_id | uuid          | Не        | FK enrollments UNIQUE              |
| payment_plans.plan_type     | varchar(32)   | Не        | ONE_TIME/FIXED_INSTALLMENTS/CUSTOM |
| payment_plans.total_amount  | numeric(18,2) | Не        |                                    |
| payment_plans.currency      | char(3)       | Не        |                                    |
| payment_plans.status        | varchar(32)   | Не        | ACTIVE/COMPLETED/CANCELLED         |
| installments.id             | uuid          | Не        | PK                                 |
| installments.plan_id        | uuid          | Не        | FK payment_plans                   |
| installments.sequence_no    | integer       | Не        | 1..N                               |
| installments.due_date       | date          | Не        |                                    |
| installments.amount         | numeric(18,2) | Не        | \>0                                |
| installments.description    | varchar(255)  | Да        |                                    |

### **Constraints**

- UNIQUE(payment_plans.enrollment_id).

- UNIQUE(installments.plan_id,installments.sequence_no).

- CHECK(installments.amount \> 0).

- sum(installments.amount)=payment_plans.total_amount се валидира в domain transaction преди activation.

### **Indexes**

- ix_installments\_\_due_date(due_date).

## **7.5 app.payment_allocations**

Append-oriented mapping на входящ bank transaction към Enrollment/Installment или enrollment-level credit.

> **MVP (2026-10-11, migration participants 0002):** плащанията се потвърждават ръчно — човек отбелязва получените вноски (една или няколко наведнъж). Таблицата е създадена **без** `bank_transaction_id` (добавя се с bank import, spec 13), с колона `received_on date NOT NULL` (датата, на която е получено плащането), `kind` само INSTALLMENT/REVERSAL и `source` само MANUAL. Няма частични плащания: една INSTALLMENT allocation покрива цялата вноска. Индексите са `ix_pay_alloc__enrollment` и `ix_pay_alloc__installment` (Django ограничава имената до 30 символа).

| **Колона**             | **SQL тип**   | **NULL?** | **Правило / значение**                |
|------------------------|---------------|-----------|---------------------------------------|
| id                     | uuid          | Не        | PK                                    |
| bank_transaction_id    | uuid          | Не        | FK bank_transactions                  |
| enrollment_id          | uuid          | Не        | FK enrollments                        |
| installment_id         | uuid          | Да        | FK installments                       |
| kind                   | varchar(24)   | Не        | INSTALLMENT/CREDIT/REVERSAL           |
| source                 | varchar(32)   | Не        | AUTO_CONFIRMED/MANUAL/IMPORT_ASSISTED |
| amount                 | numeric(18,2) | Не        | Positive; signed effect derived       |
| reverses_allocation_id | uuid          | Да        | Self FK when REVERSAL                 |
| received_on            | date          | Не        | MVP: date the payment was received    |
| created_at             | timestamptz   | Не        |                                       |
| created_by             | uuid          | Не        | FK users or system user               |

### **Constraints**

- CHECK(amount \> 0).

- INSTALLMENT ⇒ installment_id IS NOT NULL.

- CREDIT ⇒ installment_id IS NULL.

- REVERSAL ⇒ reverses_allocation_id IS NOT NULL.

- Domain transaction enforces same Enrollment, currency, transaction capacity and reversal limits.

### **Indexes**

- ix_payment_allocations\_\_transaction(bank_transaction_id).

- ix_payment_allocations\_\_enrollment(enrollment_id).

- ix_payment_allocations\_\_installment(installment_id) WHERE installment_id IS NOT NULL.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Implementation note<br />
</strong>REVERSAL не UPDATE-ва оригиналния allocation. Financial balance views изчисляват +amount за INSTALLMENT/CREDIT и -amount за REVERSAL.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **7.6 app.enrollment_cancellations**

Immutable-ish settlement decision за cancellation в MVP.

| **Колона**            | **SQL тип**      | **NULL?** | **Правило / значение**                                             |
|-----------------------|------------------|-----------|--------------------------------------------------------------------|
| id                    | uuid             | Не        | PK                                                                 |
| enrollment_id         | uuid             | Не        | FK enrollments                                                     |
| reason_code           | varchar(32)      | Не        | CUSTOMER_REQUEST/DUPLICATE/COURSE_CANCELLED/ADMIN_CORRECTION/OTHER |
| reason_text           | text             | Да        |                                                                    |
| original_agreed_price | numeric(18,2)    | Не        | Snapshot                                                           |
| retained_amount       | numeric(18,2)    | Не        | \>=0                                                               |
| refund_due            | numeric(18,2)    | Не        | \>=0                                                               |
| status                | varchar(32)      | Не        | DRAFT/APPROVED/SETTLED/CANCELLED                                   |
| approved_at           | timestamptz      | Да        |                                                                    |
| approved_by           | uuid             | Да        | FK users                                                           |
| created_at/by         | timestamp + uuid | Не        |                                                                    |
| lock_version          | integer          | Не        | default 1                                                          |

### **Constraints**

- UNIQUE(enrollment_id) in MVP.

- CHECK(retained_amount \>= 0 AND refund_due \>= 0).

## **7.7 app.refunds**

Изходящо връщане към платец/курсист.

| **Колона**                 | **SQL тип**      | **NULL?** | **Правило / значение**                 |
|----------------------------|------------------|-----------|----------------------------------------|
| id                         | uuid             | Не        | PK                                     |
| enrollment_id              | uuid             | Не        | FK enrollments                         |
| cancellation_id            | uuid             | Да        | FK enrollment_cancellations            |
| refund_type                | varchar(32)      | Не        | OVERPAYMENT/CANCELLATION/CORRECTION    |
| amount                     | numeric(18,2)    | Не        | \>0                                    |
| currency                   | char(3)          | Не        |                                        |
| destination_iban_encrypted | bytea            | Да        | Only if needed                         |
| destination_iban_last4     | char(4)          | Да        |                                        |
| status                     | varchar(32)      | Не        | PLANNED/APPROVED/PAID/FAILED/CANCELLED |
| bank_transaction_id        | uuid             | Да        | FK bank_transactions                   |
| approved_at/by             | timestamp + uuid | Да        |                                        |
| paid_at                    | timestamptz      | Да        |                                        |
| created_at/by              | timestamp + uuid | Не        |                                        |
| updated_at/by              | timestamp + uuid | Да        |                                        |
| lock_version               | integer          | Не        | default 1                              |

### **Constraints**

- CHECK(amount \> 0).

- Partial UNIQUE(bank_transaction_id) WHERE bank_transaction_id IS NOT NULL.

### **Indexes**

- ix_refunds\_\_status(status).

- ix_refunds\_\_enrollment(enrollment_id).

## **7.8 app.sales_documents**

Invoice/credit note/other document metadata. PDF е GeneratedDocument.

| **Колона**            | **SQL тип**      | **NULL?** | **Правило / значение**                          |
|-----------------------|------------------|-----------|-------------------------------------------------|
| id                    | uuid             | Не        | PK                                              |
| company_id            | uuid             | Не        | FK companies                                    |
| enrollment_id         | uuid             | Не        | FK enrollments                                  |
| payer_id              | uuid             | Да        | FK payers; nullable for SELF                    |
| payer_snapshot_json   | jsonb            | Не        | Immutable billed party snapshot when FINAL      |
| document_type         | varchar(32)      | Не        | INVOICE/CREDIT_NOTE/OTHER                       |
| source_event_type     | varchar(32)      | Не        | ADVANCE_PAYMENT/SERVICE_EVENT/CORRECTION/REFUND |
| source_event_id       | varchar(128)     | Не        | Trace to event                                  |
| number                | varchar(64)      | Не        | Official/business number                        |
| issue_date            | date             | Не        |                                                 |
| amount                | numeric(18,2)    | Не        | Can be signed/semantic by document_type         |
| currency              | char(3)          | Не        |                                                 |
| status                | varchar(32)      | Не        | DRAFT/FINAL/VOID                                |
| generated_document_id | uuid             | Да        | FK generated_documents                          |
| legal_rule_set_id     | uuid             | Не        | FK legal_rule_sets                              |
| created_at/by         | timestamp + uuid | Не        |                                                 |
| finalized_at/by       | timestamp + uuid | Да        |                                                 |

### **Constraints**

- UNIQUE(company_id,number).

- FINAL requires generated_document_id and non-empty payer_snapshot_json enforced in domain transaction.

### **Indexes**

- ix_sales_documents\_\_enrollment(enrollment_id).

- ix_sales_documents\_\_issue_date(company_id,issue_date).

# **8. Files, document templates и legal rules**

## **8.1 app.stored_files**

Общ metadata слой за файлове в object/filesystem storage.

| **Колона**        | **SQL тип**  | **NULL?** | **Правило / значение**              |
|-------------------|--------------|-----------|-------------------------------------|
| id                | uuid         | Не        | PK                                  |
| company_id        | uuid         | Не        | FK companies                        |
| storage_key       | text         | Не        | Opaque server-generated key         |
| original_filename | varchar(255) | Не        | Sanitized display name              |
| media_type        | varchar(100) | Не        | Allowlisted MIME                    |
| size_bytes        | bigint       | Не        | \>=0                                |
| sha256            | char(64)     | Не        | Integrity hash                      |
| status            | varchar(32)  | Не        | ACTIVE/SUPERSEDED/DELETED_LOGICALLY |
| created_at        | timestamptz  | Не        |                                     |
| created_by        | uuid         | Да        | FK users/system                     |

### **Constraints**

- UNIQUE(storage_key).

- CHECK(size_bytes \>= 0).

### **Indexes**

- ix_stored_files\_\_company_created(company_id,created_at).

## **8.2 app.document_templates**

Versioned internal document templates.

| **Колона**    | **SQL тип**      | **NULL?** | **Правило / значение** |
|---------------|------------------|-----------|------------------------|
| id            | uuid             | Не        | PK                     |
| company_id    | uuid             | Не        | FK companies           |
| code          | varchar(64)      | Не        | TRAINER_CONTRACT etc.  |
| document_type | varchar(64)      | Не        |                        |
| version_no    | integer          | Не        | \>=1                   |
| valid_from    | date             | Не        |                        |
| valid_to      | date             | Да        |                        |
| status        | varchar(32)      | Не        | DRAFT/ACTIVE/RETIRED   |
| file_id       | uuid             | Не        | FK stored_files        |
| checksum      | char(64)         | Не        | Template content hash  |
| created_at/by | timestamp + uuid | Не        |                        |

### **Constraints**

- UNIQUE(company_id,code,version_no).

- CHECK(valid_to IS NULL OR valid_to \>= valid_from).

- No overlapping ACTIVE validity windows enforced by domain service in v1.

## **8.3 app.generated_documents**

Versioned generated artifact metadata.

| **Колона**    | **SQL тип**  | **NULL?** | **Правило / значение**          |
|---------------|--------------|-----------|---------------------------------|
| id            | uuid         | Не        | PK                              |
| company_id    | uuid         | Не        | FK companies                    |
| document_type | varchar(64)  | Не        |                                 |
| template_id   | uuid         | Да        | FK document_templates           |
| source_type   | varchar(64)  | Не        |                                 |
| source_id     | uuid         | Не        | Internal source id              |
| version_no    | integer      | Не        | \>=1                            |
| status        | varchar(32)  | Не        | GENERATED/FINAL/SUPERSEDED/VOID |
| file_id       | uuid         | Не        | FK stored_files                 |
| mime_type     | varchar(100) | Не        |                                 |
| checksum      | char(64)     | Не        |                                 |
| generated_at  | timestamptz  | Не        |                                 |
| generated_by  | uuid         | Да        | FK users/system                 |
| finalized_at  | timestamptz  | Да        |                                 |

### **Constraints**

- UNIQUE(company_id,document_type,source_type,source_id,version_no).

- FINAL rows immutable by service.

### **Indexes**

- ix_generated_documents\_\_source(source_type,source_id).

## **8.4 app.legal_rule_sets**

Versioned legal/calculation parameter bundles.

| **Колона**                | **SQL тип**      | **NULL?** | **Правило / значение**     |
|---------------------------|------------------|-----------|----------------------------|
| id                        | uuid             | Не        | PK                         |
| code                      | varchar(64)      | Не        | BG-2026-02 etc.            |
| jurisdiction              | char(2)          | Не        | BG baseline                |
| version_no                | integer          | Не        | \>=1                       |
| valid_from                | date             | Не        |                            |
| valid_to                  | date             | Да        |                            |
| status                    | varchar(32)      | Не        | DRAFT/ACTIVE/RETIRED       |
| parameters                | jsonb            | Не        | Reviewed canonical payload |
| parameters_schema_version | integer          | Не        | default 1                  |
| source_notes              | text             | Да        | Official source notes      |
| checksum                  | char(64)         | Не        | Canonical payload hash     |
| created_at/by             | timestamp + uuid | Не        |                            |
| activated_at/by           | timestamp + uuid | Да        |                            |

### **Constraints**

- UNIQUE(code,version_no).

- CHECK(valid_to IS NULL OR valid_to \>= valid_from).

- ACTIVE row immutable; no retroactive silent edits.

### **Indexes**

- ix_legal_rule_sets\_\_validity(jurisdiction,valid_from,valid_to).

> **Built 2026-11-03 (app `legal`, migrations 0001–0002, ADR-0003):** statuses DRAFT/ACTIVE/RETIRED;
> partial UNIQUE(code) WHERE status='ACTIVE'; `lock_version`, `updated_at`; `created_by` nullable (seeded rows).
> One set covers all dimensions for its period (MVP). `parameters` = expense rate, tax rate, minimum wage,
> maximum insurable income, rounding, contribution components (person/payer rates, birth cohort).
> Seeded as DRAFT: BG-CIVIL-2026-01 and BG-CIVIL-2026-08. Index name `ix_legal_rules__validity` (30-char limit).

# **9. Compliance batches**

## **9.1 app.compliance_batches**

Company-level container for D1/D6/чл.55/чл.73 payload lifecycle.

| **Колона**         | **SQL тип**      | **NULL?** | **Правило / значение**                            |
|--------------------|------------------|-----------|---------------------------------------------------|
| id                 | uuid             | Не        | PK                                                |
| company_id         | uuid             | Не        | FK companies                                      |
| type               | varchar(32)      | Не        | D1/D6/ART55/ART73/OTHER                           |
| period_start       | date             | Не        |                                                   |
| period_end         | date             | Не        |                                                   |
| due_date           | date             | Не        |                                                   |
| status             | varchar(32)      | Не        | DRAFT/READY/SUBMITTED/ACCEPTED/REJECTED/CANCELLED |
| submitted_at       | timestamptz      | Да        |                                                   |
| submitted_by       | uuid             | Да        | FK users                                          |
| external_reference | varchar(255)     | Да        | Incoming/reference no.                            |
| response_summary   | text             | Да        | No sensitive payload                              |
| created_at/by      | timestamp + uuid | Не        |                                                   |
| updated_at/by      | timestamp + uuid | Да        |                                                   |
| lock_version       | integer          | Не        | default 1                                         |

### **Constraints**

- CHECK(period_end \>= period_start).

- CHECK(due_date \>= period_start).

### **Indexes**

- ix_compliance_batches\_\_company_type_period(company_id,type,period_start,period_end).

- ix_compliance_batches\_\_status_due(status,due_date).

## **9.2 app.compliance_batch_items**

Type-specific rows with traceability to trainer/assignment/calculation.

| **Колона**             | **SQL тип**   | **NULL?** | **Правило / значение**                    |
|------------------------|---------------|-----------|-------------------------------------------|
| id                     | uuid          | Не        | PK                                        |
| batch_id               | uuid          | Не        | FK compliance_batches                     |
| item_kind              | varchar(32)   | Не        | PERSON_MONTH/CALCULATION/PAYOUT/AGGREGATE |
| trainer_id             | uuid          | Да        | FK trainers                               |
| assignment_id          | uuid          | Да        | FK trainer_assignments                    |
| fee_calculation_id     | uuid          | Да        | FK fee_calculations                       |
| period_month           | date          | Да        |                                           |
| amount                 | numeric(18,2) | Да        |                                           |
| details_schema_version | integer       | Не        | default 1                                 |
| details                | jsonb         | Не        | Validated schema by batch type            |
| created_at             | timestamptz   | Не        |                                           |

### **Constraints**

- Schema-specific requirements се enforce-ват в serializer/domain validation before READY.

### **Indexes**

- ix_compliance_items\_\_batch(batch_id).

- ix_compliance_items\_\_assignment(assignment_id) WHERE assignment_id IS NOT NULL.

# **10. Process C — reporting, exports и reconciliation**

## **10.1 app.reporting_periods**

Versioned/lockable reporting snapshot boundary.

| **Колона**           | **SQL тип**      | **NULL?** | **Правило / значение**        |
|----------------------|------------------|-----------|-------------------------------|
| id                   | uuid             | Не        | PK                            |
| company_id           | uuid             | Не        | FK companies                  |
| period_type          | varchar(16)      | Не        | MONTH/QUARTER/YEAR/CUSTOM     |
| start_date           | date             | Не        |                               |
| end_date             | date             | Не        |                               |
| status               | varchar(32)      | Не        | OPEN/REVIEW/LOCKED/SUPERSEDED |
| revision             | integer          | Не        | \>=1                          |
| data_cutoff_at       | timestamptz      | Да        | Set on REVIEW/LOCKED          |
| locked_at            | timestamptz      | Да        |                               |
| locked_by            | uuid             | Да        | FK users                      |
| supersedes_period_id | uuid             | Да        | Self FK                       |
| notes                | text             | Да        |                               |
| created_at/by        | timestamp + uuid | Не        |                               |
| lock_version         | integer          | Не        | default 1                     |

### **Constraints**

- UNIQUE(company_id,period_type,start_date,end_date,revision).

- CHECK(end_date \>= start_date AND revision \>= 1).

- Partial unique current revision recommended WHERE status \<\> SUPERSEDED.

### **Indexes**

- ix_reporting_periods\_\_company_dates(company_id,start_date,end_date).

## **10.2 app.accounting_export_profiles**

Configurable mapping/profile for external accounting format.

| **Колона**       | **SQL тип**      | **NULL?** | **Правило / значение**    |
|------------------|------------------|-----------|---------------------------|
| id               | uuid             | Не        | PK                        |
| company_id       | uuid             | Не        | FK companies              |
| code             | varchar(64)      | Не        | Unique per company        |
| name             | varchar(255)     | Не        |                           |
| format           | varchar(24)      | Не        | CSV/XLSX/JSON/ZIP_PACKAGE |
| schema_version   | varchar(32)      | Не        | External mapping contract |
| mapping_json     | jsonb            | Не        | Column mapping/settings   |
| include_sections | jsonb            | Не        | Section allowlist         |
| is_active        | boolean          | Не        | default true              |
| created_at/by    | timestamp + uuid | Не        |                           |
| updated_at/by    | timestamp + uuid | Да        |                           |
| lock_version     | integer          | Не        | default 1                 |

### **Constraints**

- UNIQUE(company_id,code).

## **10.3 app.accounting_export_runs**

Immutable export snapshot lifecycle tied to ReportingPeriod.

| **Колона**               | **SQL тип**      | **NULL?** | **Правило / значение**                                   |
|--------------------------|------------------|-----------|----------------------------------------------------------|
| id                       | uuid             | Не        | PK                                                       |
| company_id               | uuid             | Не        | FK companies                                             |
| reporting_period_id      | uuid             | Не        | FK reporting_periods                                     |
| profile_id               | uuid             | Не        | FK accounting_export_profiles                            |
| profile_version_snapshot | jsonb            | Не        | Immutable mapping snapshot                               |
| status                   | varchar(32)      | Не        | DRAFT/VALIDATED/GENERATED/DELIVERED/CANCELLED/SUPERSEDED |
| idempotency_key          | varchar(128)     | Не        | Command key                                              |
| row_count                | integer          | Да        | Set after generation                                     |
| total_summary_json       | jsonb            | Да        | Control totals                                           |
| generated_document_id    | uuid             | Да        | FK generated_documents                                   |
| generated_at/by          | timestamp + uuid | Да        |                                                          |
| delivered_at/by          | timestamp + uuid | Да        |                                                          |
| supersedes_run_id        | uuid             | Да        | Self FK                                                  |
| created_at/by            | timestamp + uuid | Не        |                                                          |

### **Constraints**

- UNIQUE(company_id,idempotency_key).

- CHECK(row_count IS NULL OR row_count \>= 0).

### **Indexes**

- ix_export_runs\_\_period_status(reporting_period_id,status).

## **10.4 app.accounting_export_lines**

Persisted canonical rows for GENERATED runs; enables byte-for-byte auditability.

| **Колона**    | **SQL тип**   | **NULL?** | **Правило / значение**                                            |
|---------------|---------------|-----------|-------------------------------------------------------------------|
| id            | uuid          | Не        | PK                                                                |
| export_run_id | uuid          | Не        | FK accounting_export_runs                                         |
| sequence_no   | integer       | Не        | Stable ordering                                                   |
| section       | varchar(32)   | Не        | RECEIPT/REFUND/TRAINER_FEE/PAYOUT/CONTRIBUTION/TAX/SALES_DOCUMENT |
| source_type   | varchar(64)   | Не        |                                                                   |
| source_id     | varchar(128)  | Не        | Internal/external source ref                                      |
| event_date    | date          | Не        |                                                                   |
| amount        | numeric(18,2) | Не        | Signed semantics by section                                       |
| currency      | char(3)       | Не        |                                                                   |
| payload_json  | jsonb         | Не        | Canonical mapped row                                              |
| source_hash   | char(64)      | Не        | Detect drift                                                      |

### **Constraints**

- UNIQUE(export_run_id,sequence_no).

### **Indexes**

- ix_export_lines\_\_source(source_type,source_id).

## **10.5 app.reconciliation_issues**

Persisted issues produced by Process C consistency checks.

| **Колона**      | **SQL тип** | **NULL?** | **Правило / значение**                                                                                                   |
|-----------------|-------------|-----------|--------------------------------------------------------------------------------------------------------------------------|
| id              | uuid        | Не        | PK                                                                                                                       |
| company_id      | uuid        | Не        | FK companies                                                                                                             |
| period_id       | uuid        | Да        | FK reporting_periods                                                                                                     |
| issue_type      | varchar(64) | Не        | UNALLOCATED_BANK_TX/PAYOUT_NOT_RECONCILED/REFUND_NOT_RECONCILED/SOURCE_CHANGED_AFTER_CUTOFF/CONTROL_TOTAL_MISMATCH/OTHER |
| source_type     | varchar(64) | Не        |                                                                                                                          |
| source_id       | uuid        | Да        | Affected internal entity                                                                                                 |
| severity        | varchar(16) | Не        | INFO/WARNING/BLOCKING                                                                                                    |
| status          | varchar(24) | Не        | OPEN/ACKNOWLEDGED/RESOLVED/WAIVED                                                                                        |
| resolution_note | text        | Да        | Required for WAIVED                                                                                                      |
| resolved_at     | timestamptz | Да        |                                                                                                                          |
| resolved_by     | uuid        | Да        | FK users                                                                                                                 |
| created_at      | timestamptz | Не        |                                                                                                                          |

### **Constraints**

- WAIVED requires resolution_note; enforced in domain service.

### **Indexes**

- ix_reconciliation_issues\_\_period_status(period_id,status).

- ix_reconciliation_issues\_\_company_severity(company_id,severity,status).

# **11. Shared application infrastructure tables**

## **11.1 app.idempotency_records**

Persistent command deduplication contract from 06.

| **Колона**      | **SQL тип**  | **NULL?** | **Правило / значение**                   |
|-----------------|--------------|-----------|------------------------------------------|
| id              | uuid         | Не        | PK                                       |
| company_id      | uuid         | Не        | FK companies                             |
| operation       | varchar(96)  | Не        | Stable command name                      |
| idempotency_key | varchar(128) | Не        | Client/generated key                     |
| request_hash    | char(64)     | Не        | Canonical request body hash              |
| state           | varchar(24)  | Не        | IN_PROGRESS/COMPLETED/FAILED             |
| http_status     | integer      | Да        | Stored response status                   |
| response_json   | jsonb        | Да        | Sanitized response or resource reference |
| resource_type   | varchar(64)  | Да        |                                          |
| resource_id     | uuid         | Да        |                                          |
| created_at      | timestamptz  | Не        |                                          |
| completed_at    | timestamptz  | Да        |                                          |
| expires_at      | timestamptz  | Да        | Retention policy                         |

### **Constraints**

- UNIQUE(company_id,operation,idempotency_key).

- Same key + different request_hash ⇒ 409 at service layer.

### **Indexes**

- ix_idempotency_records\_\_expires(expires_at).

## **11.2 app.background_jobs**

Persistent async job metadata and optional DB-backed queue lease.

| **Колона**           | **SQL тип**  | **NULL?** | **Правило / значение**                              |
|----------------------|--------------|-----------|-----------------------------------------------------|
| id                   | uuid         | Не        | PK                                                  |
| company_id           | uuid         | Не        | FK companies                                        |
| job_type             | varchar(64)  | Не        | DOCUMENT_GENERATE/BANK_IMPORT/ACCOUNTING_EXPORT/... |
| status               | varchar(24)  | Не        | QUEUED/RUNNING/SUCCEEDED/FAILED/CANCELLED           |
| requested_by         | uuid         | Да        | FK users/system                                     |
| request_payload_json | jsonb        | Не        | Sanitized                                           |
| progress_percent     | smallint     | Да        | 0..100                                              |
| result_type          | varchar(64)  | Да        |                                                     |
| result_id            | uuid         | Да        |                                                     |
| attempt_count        | integer      | Не        | default 0                                           |
| max_attempts         | integer      | Не        | default policy                                      |
| last_error_code      | varchar(96)  | Да        | No stack/PII                                        |
| idempotency_key      | varchar(128) | Да        |                                                     |
| available_at         | timestamptz  | Не        | Retry schedule                                      |
| locked_at            | timestamptz  | Да        | Worker lease                                        |
| locked_by            | varchar(128) | Да        | Worker id                                           |
| heartbeat_at         | timestamptz  | Да        |                                                     |
| created_at           | timestamptz  | Не        |                                                     |
| started_at           | timestamptz  | Да        |                                                     |
| finished_at          | timestamptz  | Да        |                                                     |

### **Constraints**

- CHECK(progress_percent IS NULL OR progress_percent BETWEEN 0 AND 100).

- CHECK(attempt_count \>= 0 AND max_attempts \>= 1).

### **Indexes**

- ix_background_jobs\_\_queue(status,available_at).

- ix_background_jobs\_\_company_created(company_id,created_at).

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Implementation note<br />
</strong>При DB-backed worker се използва SELECT ... FOR UPDATE SKIP LOCKED. Ако по-късно се въведе Redis/Celery, тази таблица остава system-of-record за job lifecycle.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **11.3 app.outbox_events**

Transactional outbox за reliable internal events.

| **Колона**      | **SQL тип** | **NULL?** | **Правило / значение**       |
|-----------------|-------------|-----------|------------------------------|
| id              | uuid        | Не        | PK                           |
| company_id      | uuid        | Не        | FK companies                 |
| event_type      | varchar(96) | Не        |                              |
| aggregate_type  | varchar(64) | Не        |                              |
| aggregate_id    | uuid        | Не        |                              |
| payload_version | integer     | Не        | \>=1                         |
| payload_json    | jsonb       | Не        | Minimal IDs/data, no secrets |
| occurred_at     | timestamptz | Не        |                              |
| processed_at    | timestamptz | Да        |                              |
| attempt_count   | integer     | Не        | default 0                    |
| last_error_code | varchar(96) | Да        |                              |

### **Constraints**

- CHECK(payload_version \>= 1 AND attempt_count \>= 0).

### **Indexes**

- ix_outbox_events\_\_pending(processed_at,occurred_at) WHERE processed_at IS NULL.

## **11.4 app.audit_events**

Append-only audit trail. Schema follows 06 and supersedes the narrower 02 shape.

| **Колона**    | **SQL тип** | **NULL?** | **Правило / значение**         |
|---------------|-------------|-----------|--------------------------------|
| id            | uuid        | Не        | PK                             |
| company_id    | uuid        | Не        | FK companies                   |
| occurred_at   | timestamptz | Не        | UTC                            |
| actor_type    | varchar(24) | Не        | USER/SYSTEM_JOB                |
| actor_id      | uuid        | Да        | User or job ID                 |
| action        | varchar(96) | Не        | Stable action code             |
| resource_type | varchar(64) | Не        |                                |
| resource_id   | uuid        | Не        |                                |
| request_id    | varchar(64) | Да        | Correlation                    |
| ip_address    | inet        | Да        | Admin context                  |
| before_json   | jsonb       | Да        | Allowlisted/masked only        |
| after_json    | jsonb       | Да        | Allowlisted/masked only        |
| metadata_json | jsonb       | Не        | Reason/related IDs; no secrets |

### **Constraints**

- Application DB role receives SELECT + INSERT only; no UPDATE/DELETE.

### **Indexes**

- ix_audit_events\_\_resource(resource_type,resource_id,occurred_at).

- ix_audit_events\_\_company_time(company_id,occurred_at).

- ix_audit_events\_\_request(request_id) WHERE request_id IS NOT NULL.

# **12. Foreign-key and delete policy**

Hard delete е изключение. Legal/financial records се пазят и се приключват чрез status/supersede/reversal. FK delete actions не трябва да позволяват случайно изтриване на история.

| **Категория**                         | **ON DELETE**                      | **Примери**                                                                                                                                        |
|---------------------------------------|------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------|
| Business root → legal/financial child | RESTRICT / NO ACTION               | Trainer → Assignment; Assignment → Contract/Calculation; Enrollment → Allocation/Refund.                                                           |
| Master user referenced by history     | RESTRICT                           | accepted_by, approved_by, generated_by. User се DISABLED, не се delete-ва.                                                                         |
| Pure join tables                      | CASCADE                            | user_roles, role_permissions.                                                                                                                      |
| Sessions (django_session)            | No FK (payload holds user id)                  | django_session; User се DISABLED, не се delete-ва. |
| Derived export lines                  | CASCADE from DRAFT export run only | DB FK може CASCADE; application забранява delete след GENERATED.                                                                                   |
| Self-version links                    | RESTRICT                           | supersedes\_\* links.                                                                                                                              |

# **13. Derived views — без дублиране на финансови totals**

Derived стойности не се записват като ръчни полета. За удобни и консистентни queries v1 може да създаде regular PostgreSQL views. Те са read-only interface за reports/UI, не нов source of truth.

| **View**                              | **Изчислява**                                                                          |
|---------------------------------------|----------------------------------------------------------------------------------------|
| app.v_current_trainer_contract        | Текущ SIGNED contract per assignment.                                                  |
| app.v_current_insurance_declaration   | Текущ CONFIRMED declaration.                                                           |
| app.v_current_trainer_tax_instruction | Текущ CONFIRMED tax instruction.                                                       |
| app.v_current_fee_calculation         | Текущ APPROVED calculation.                                                            |
| app.v_installment_financials          | Applied - reversal allocations; paid/outstanding; derived UNPAID/PARTIAL/PAID/OVERDUE. |
| app.v_enrollment_financials           | Agreed price, installment-paid, credit, refund facts, outstanding и payment status.    |
| app.v_bank_transaction_reconciliation | Allocated total, unallocated amount, reconciliation state diagnostics.                 |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Без materialized views в MVP<br />
</strong>Очакваният обем е малък/среден. Regular views + правилни indexes са достатъчни. Materialized projection се въвежда само след измерен performance проблем и с explicit refresh semantics.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **14. Index strategy и query performance**

| **Правило**             | **Решение**                                                                                                   |
|-------------------------|---------------------------------------------------------------------------------------------------------------|
| FK indexes              | Всеки FK, който участва в list/filter/join, има index; PostgreSQL не създава автоматично index за FK.         |
| Workflow queues         | Composite indexes status + due_date/created_at за assignments, payouts, compliance, jobs.                     |
| Human codes             | UNIQUE B-tree, scoped по company когато root е company-scoped.                                                |
| Dates                   | booking_date, due_date, issue_date, reporting period boundaries.                                              |
| JSONB                   | Без GIN по подразбиране. Добавя се само при реален query use case; snapshots не са general search store.      |
| Text search             | Без pg_trgm/FTS в v1. Малките списъци използват allowlisted ILIKE/search; extension се добавя само при нужда. |
| Partial indexes         | Current/active versions, pending outbox, non-null bank references.                           |
| Large-table maintenance | След production growth: EXPLAIN ANALYZE, pg_stat_statements и measured index changes; не index-everything.    |

# **15. Transactions, locking и consistency**

| **Сценарий**          | **DB strategy**                                                                                                                                                          |
|-----------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Aggregate update      | Optimistic lock: UPDATE ... WHERE id=:id AND lock_version=:expected; increment version. 0 rows ⇒ 409 stale version.                                                      |
| Payment allocation    | Short transaction; lock BankTransaction + relevant Enrollment/Installment rows with SELECT FOR UPDATE; validate capacity/outstanding; insert allocations + audit/outbox. |
| Business counter      | SELECT FOR UPDATE counter row, increment, return allocated number.                                                                                                       |
| Approve calculation   | Validate current versions; insert/mark approved snapshot + state transition + audit/outbox in one transaction.                                                           |
| Confirm payout/refund | Validate bank transaction direction/currency/amount + unique reconciliation; update workflow + audit atomically.                                                         |
| Background job claim  | FOR UPDATE SKIP LOCKED if DB-backed queue.                                                                                                                               |
| Isolation level       | READ COMMITTED baseline. Serializable не е global default; explicit locks/invariants handle hot paths.                                                                   |
| External I/O          | Никога inside long DB transaction. Transaction records job/outbox intent; worker performs file/API work after commit.                                                    |

# **16. Django migration policy**

<img src="assets/07/media/image2.png" style="width:6.7in;height:0.48147in" />

## **16.1 Един migration graph**

Всеки Django app има собствен линеен migration graph, а cross-app зависимостите са explicit (`dependencies`). Multiple leaf nodes в един app не се приемат в main branch (CI проверява). `makemigrations --merge` се допуска само като контролирана временна операция и преди release графът отново е single-leaf per app.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>backend/&lt;app&gt;/migrations/ # per-app linear migration graph<br />
core/migrations/0001_core_auth.py<br />
courses/migrations/0001_courses.py<br />
banking/migrations/0001_banking.py<br />
trainers/migrations/0001_process_b.py<br />
participants/migrations/0001_process_a.py<br />
legal_rules/, documents/, compliance/ migrations/0001_*.py<br />
reporting/migrations/0001_process_c.py<br />
shared/migrations/0001_shared_runtime.py (idempotency, jobs, outbox); audit/migrations/0001_audit.py<br />
&lt;app&gt;/migrations/00NN_views_indexes.py (RunSQL views, final indexes/partial uniques)</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **16.2 Revision rules**

| **Правило** | **Изискване**                                                                                             |
|-------------|-----------------------------------------------------------------------------------------------------------|
| MIG-01      | Всяка schema промяна има Django migration; няма manual ALTER в production.                                |
| MIG-02      | `makemigrations` autogeneration е помощник, не authority. Generated migration се review-ва ръчно.                            |
| MIG-03      | Migration file съдържа ясна revision message и, когато е нужно, data migration стъпки.                    |
| MIG-04      | Всеки constraint/index има explicit `name=` по naming convention от §22, за да има стабилни имена.                |
| MIG-05      | API процесът НЕ изпълнява `manage.py migrate` автоматично при startup. Migrations са отделен deploy step/job. |
| MIG-06      | Production migration state трябва да съвпада с release-очакваните leaf migrations на всички apps преди readiness да стане green.       |
| MIG-07      | Няма rewrite на вече production-applied migration. Корекция = нов revision.                               |
| MIG-08      | `RunPython`/`RunSQL` data migrations са idempotent, използват `apps.get_model`, не импортират текущите models и имат reverse или изричен `noop`. |

## **16.3 Expand → migrate → contract**

Breaking schema промени след първия production release се реализират по expand/contract модел, така че старата и новата версия на приложението да могат временно да съществуват по време на deploy.

1\. EXPAND: добави nullable/new column/table/index без да премахва старото.

2\. DEPLOY compatible code: пише новите данни и чете с fallback.

3\. BACKFILL: отделен idempotent job/data migration попълва старите rows на batches.

4\. VERIFY: constraints и completeness checks.

5\. CONTRACT: в следващ release направи NOT NULL/премахни старо поле/стар код.

## **16.4 Destructive migrations**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Забранени като едностъпков deploy<br />
</strong>DROP COLUMN, type rewrite, table rename/removal или massive UPDATE не се пускат едновременно с код, който още зависи от старото. Production rollback не разчита на blind reverse migration (`migrate APP PREVIOUS`) след като новата версия е записала данни.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **16.5 Data migrations**

| **Тема**          | **Правило**                                                                                                               |
|-------------------|---------------------------------------------------------------------------------------------------------------------------|
| Idempotency       | Backfill може да се рестартира без дублиране/повреда.                                                                     |
| Batching          | Големи backfills са worker/job, не дълга blocking DDL transaction.                                                        |
| Audit             | Schema migrations не създават business AuditEvent за всеки row; migration run се логва operationally.                     |
| LegalRuleSet      | Правни rule payload-и не се „измислят“ в schema migration. Зареждат се чрез reviewed seed/import с checksum/source notes. |
| Roles/permissions | Reference permissions могат да имат deterministic seed migration; updates са additive и tested.                           |
| PII               | Няма plaintext transform/logging на encrypted fields.                                                                     |

# **17. Initial migration plan before first production release**

| **Migration set**          | **Съдържание**                                                                                               | **Acceptance gate**                                      |
|----------------------------|--------------------------------------------------------------------------------------------------------------|----------------------------------------------------------|
| 0001_core_auth             | app schema; companies; users (custom Django user model); roles; permissions; join tables; counters; django_session.              | Login/RBAC schema tests pass.                            |
| 0002_courses_banking       | courses; bank_accounts; import batches; bank_transactions.                                                   | Duplicate import/fingerprint constraints verified.       |
| 0003_process_b             | trainers; assignments; contracts; declarations/months; tax instructions; acceptances; calculations; payouts. | State prerequisite queries and version constraints pass. |
| 0004_process_a             | participants; payers; enrollments; plans/installments; allocations; cancellations; refunds; sales_documents. | Allocation/reversal/balance integration tests pass.      |
| 0005_docs_rules_compliance | stored_files; templates; generated_documents; legal_rule_sets; compliance batches/items.                     | Immutable/version query tests pass.                      |
| 0006_process_c             | reporting periods; export profiles/runs/lines; reconciliation issues.                                        | Period revision + export traceability tests pass.        |
| 0007_shared_runtime        | idempotency; background_jobs; outbox; audit.                                                                 | Retry/idempotency/audit infrastructure tests pass.       |
| 0008_views_indexes         | Derived views + final indexes/partial uniques.                                                               | EXPLAIN sanity + view correctness tests pass.            |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Pre-production squash policy<br />
</strong>Докато няма production data, migration history може при нужда да се squash-не до clean baseline. След първото production deployment applied revisions никога не се пренаписват.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **18. Migration execution in deployment**

1\. CI създава чист PostgreSQL container и изпълнява `python manage.py migrate`.

2\. CI стартира integration tests срещу migrated schema и `makemigrations --check --dry-run` (schema drift check).

3\. Staging: автоматичен DB backup/snapshot → migration container с course_migrator → smoke tests.

4\. Production: deployment lock → pre-migration backup → migration job → schema revision verification → API/worker rollout.

5\. API readiness остава false, ако DB revision не е съвместима с release-а.

6\. След rollout: health/readiness + critical smoke tests + migration metrics/log review.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th># concept, not a final command contract<br />
docker compose run --rm migrate python manage.py migrate<br />
# then start/reload api + worker only after successful migration</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **19. Rollback and recovery strategy**

| **Ситуация**                                  | **Правилен отговор**                                                                             |
|-----------------------------------------------|--------------------------------------------------------------------------------------------------|
| App bug, schema backward-compatible           | Rollback application image; DB остава на expanded schema.                                        |
| Migration failed before commit                | PostgreSQL transactional DDL rollback where supported; fix migration and retry in staging first. |
| Migration applied, app writes new-format data | Не се пуска blind downgrade. Stop writes if needed; deploy corrective forward migration/app.     |
| Destructive/data corruption risk              | Restore from verified pre-migration backup only като controlled incident response.               |
| Index/performance issue                       | Forward migration to add/drop index; avoid schema rewind.                                        |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Operational principle<br />
</strong>„Rollback“ на production DB обичайно означава forward correction, не reverse DDL. Backup restore е последна мярка и трябва периодично да бъде реално тестван.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **20. Backup requirements around migrations**

- Production pre-migration backup/snapshot преди destructive/high-risk revisions.

- Off-site encrypted backup остава независим от server filesystem.

- Backup включва PostgreSQL + document storage metadata/content + конфигурационни references, нужни за consistency.

- Restore test на staging среда периодично и преди major schema release.

- Migration run записва release version, before revision, after revision, started/finished timestamps и result в operational logs.

# **21. Testing contract за schema и migrations**

| **Test**            | **Минимален критерий**                                                                   |
|---------------------|------------------------------------------------------------------------------------------|
| Fresh install       | Empty PostgreSQL → `manage.py migrate` → всички tables/views/constraints съществуват.   |
| Upgrade path        | Previous release schema + representative data → current head без data loss.              |
| Constraint tests    | Unique/check/FK/partial unique реално отказват invalid rows.                             |
| Concurrency tests   | Optimistic lock; duplicate idempotency; concurrent allocation; business counter.         |
| Financial views     | Allocation + reversal + credit produce expected installment/enrollment totals.           |
| Versioned snapshots | Само една current SIGNED/CONFIRMED/APPROVED row where required.                          |
| Security grants     | course_app cannot ALTER schema or UPDATE/DELETE audit_events.                            |
| Migration drift     | Django model state and migrations are synchronized; `makemigrations --check` reports no changes. |
| Backup restore      | Restored DB reaches expected migration state (`django_migrations`) and passes integrity smoke checks.         |

# **22. Django ORM / migrations implementation conventions**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th># Constraint/index naming: explicit name= on every Meta.constraints / Meta.indexes entry<br />
ix_&lt;table&gt;__&lt;cols&gt;<br />
uq_&lt;table&gt;__&lt;cols&gt;<br />
ck_&lt;table&gt;__&lt;constraint_name&gt;<br />
# Primary/foreign-key constraint names are Django-generated and are not part of the contract.<br />
<br />
# Models set explicit db_table and a UUID primary key (default=uuid.uuid4, editable=False).<br />
# Tables live in PostgreSQL schema 'app' via the connection search_path<br />
# (DATABASES OPTIONS: options=-c search_path=app); django_migrations is stored in app as well.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

- ORM model ≠ API DTO. Django model instances не се сериализират директно към клиента; DRF serializers декларират explicit fields (`fields = '__all__'` е забранено).

- Business status setters не са public generic methods; transitions минават през services/commands. Status полета не се променят чрез `save()`/`QuerySet.update()` извън services; Django admin не се използва за бизнес мутации.

- Optimistic locking (`lock_version`) е conditional UPDATE (`filter(pk=..., lock_version=...).update(lock_version=F('lock_version') + 1)`) вътре в `transaction.atomic()`; state transitions ползват `select_for_update()`.

- Column defaults, server defaults и nullable semantics се дефинират еднозначно; няма „implicit magic“ от UI.

- `on_delete` следва DB delete policy: `PROTECT` за финансови/правни children; `CASCADE` само за draft-only technical children, никога за finalized financial history.

- Money използва Decimal end-to-end (`DecimalField(max_digits=18, decimal_places=2)`).

# **23. Schema decisions that intentionally refine 02–06**

| **Решение в 07**                                                              | **Причина**                                                                                    |
|-------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------|
| Добавен company_id към User, Trainer, Participant, Payer и file/report roots. | 06 изисква server-side company scope; това го прави enforceable/efficient.                     |
| Добавени Permission + RolePermission.                                         | 06 казва permission е реалната authorization единица, а не role name.                          |
| Auth = Django built-in (custom User model + `django.contrib.sessions`); няма `user_credentials`/`user_sessions`.                                         | ADR-0001: built-in auth вместо custom adapter; 06 AUTH-01..06 остават изпълними. |
| Добавен StoredFile и file_id references.                                      | 06 дефинира общ file metadata contract; storage_key не трябва да се дублира по domain tables.  |
| PaymentAllocation използва enrollment_id + CREDIT/REVERSAL/source.            | Process A delta е по-нов от 02.                                                                |
| TrainerTaxInstruction + допълнителни month fields.                            | Process B delta е по-нов от 02.                                                                |
| ReportingPeriod/export profile/run/line/reconciliation.                       | Process C заменя общия placeholder AccountingExport от 02.                                     |
| AuditEvent използва actor_type/before/after/metadata от 06.                   | Shared contract е по-богат и е application-wide.                                               |
| VARCHAR+CHECK вместо PostgreSQL ENUM.                                         | По-безопасни schema migrations и API evolution.                                                |

# **24. Definition of Done за 07**

| **ID**    | **Критерий**                                                                                                                      |
|-----------|-----------------------------------------------------------------------------------------------------------------------------------|
| DB-DOD-01 | Всички entities от 02 + delta-ите от 03/04/05 + primitives от 06 имат конкретна table representation или изрично са derived view. |
| DB-DOD-02 | PK/FK/UNIQUE/CHECK/delete policies са определени и migration-testable.                                                            |
| DB-DOD-03 | Sensitive fields имат encryption/fingerprint design; няма requirement за plaintext logging.                                       |
| DB-DOD-04 | Financial history използва version/reversal/supersede, не destructive updates.                                                    |
| DB-DOD-05 | Derived payment totals не се дублират като mutable columns.                                                                       |
| DB-DOD-06 | Django migrations имат single-leaf-per-app policy, reviewed migrations и expand/contract правила.                                                     |
| DB-DOD-07 | Production migration path включва pre-backup, separate migration job и schema readiness verification.                             |
| DB-DOD-08 | Fresh-install и upgrade migration tests са част от CI gate.                                                                       |
| DB-DOD-09 | След приемане на документа може да започне Django models (per app) + core 0001_core_auth migration.                                   |

# **25. Следваща имплементационна стъпка**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Готовност за код<br />
</strong>След 07 не е нужно да се проектира още един абстрактен data документ. Реалната имплементация може да започне с repository skeleton → Django project/settings + constraint naming convention → migrations → 0001_core_auth → 0002_courses_banking, докато останалите process slices се добавят по вертикалния ред от 03/04/05.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

Следващият технически документ, ако искаме да продължим спецификациите преди deployment кода, е 08 — Security, Secrets & Data Protection; алтернативно може да започне repository/bootstrap имплементацията и 08 да се разработва паралелно преди production.
