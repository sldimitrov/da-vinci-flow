**06 — SHARED APPLICATION CONTRACTS**

**Общи договори между Web, API, Worker и домейна**

Техническа спецификация • v0.1

| **Параметър**       | **Стойност**                                                                                                     |
|---------------------|------------------------------------------------------------------------------------------------------------------|
| Версия              | 0.1                                                                                                              |
| Статус              | Baseline за общите application contracts                                                                         |
| Дата                | 23.09.2026                                                                                                       |
| Родителски документ | 01 — Архитектура и концепция v0.1                                                                                |
| Domain model        | 02 — DOMAIN MODEL v0.1                                                                                           |
| Процеси             | 03 — Process B; 04 — Process A; 05 — Process C                                                                   |
| Stack               | Next.js + TypeScript → Django/DRF (Python) → PostgreSQL; Docker; Worker                                               |
| Основна цел         | Единни правила за API, authentication/RBAC, errors, idempotency, concurrency, files, jobs, audit и observability |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Защо този документ е задължителен<br />
</strong>Process A, B и C не трябва да измислят различни начини за грешки, права, pagination, файлове, background jobs или idempotency. Този документ е общият договор, който всички модули следват.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, обхват и приоритет**

Shared Application Contracts определя общите технически договори между браузъра, Next.js web слоя, Django/DRF, worker процесите и PostgreSQL. Той НЕ описва бизнес логиката на конкретен процес; тя остава в 03/04/05. При конфликт общият application contract управлява транспортните и cross-cutting правила, а process specification управлява домейн правилата.

## **1.1 В обхвата**

- Authentication и session management за вътрешни потребители.

- RBAC/permissions и company/resource scoping.

- REST API conventions, versioning, JSON naming и HTTP semantics.

- Стандартен error contract и validation errors.

- Idempotency за commands с финансов или необратим ефект.

- Optimistic concurrency и защита от lost update.

- Pagination, filtering, sorting и search conventions.

- File/document upload, generation, download и integrity metadata.

- Background job lifecycle, retry и progress contract.

- AuditEvent contract и correlation IDs.

- Logging, health checks, metrics и privacy rules.

- OpenAPI като source of contract за TypeScript API client.

## **1.2 Извън обхвата**

- Бизнес state machines за TrainerAssignment, Enrollment и ReportingPeriod.

- Конкретните осигурителни, данъчни или банкови правила.

- VPN/WireGuard и host-level firewall конфигурацията.

- Docker deployment details и backup implementation.

- Public API за курсисти или обучители — такъв няма във v1.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Приоритет при противоречие<br />
</strong>01 определя архитектурните граници; 02 определя entities; 03/04/05 определят business behavior; 06 определя общия application/API contract. Реализацията не може да променя домейн правило само заради удобство на API.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **2. Request path и trust boundaries**

<img src="assets/06/media/image1.png" style="width:6.6in;height:1.32494in" />

Приложението е private-by-default. VPN допуска устройството до мрежата, но не удостоверява потребителя пред приложението. Всеки application request след VPN минава през отделна session authentication и permission check.

| **Слой**        | **Отговорност**                                                                   | **Не трябва да прави**                                           |
|-----------------|-----------------------------------------------------------------------------------|------------------------------------------------------------------|
| Caddy           | TLS termination, reverse proxy, security headers, request size limits             | Бизнес authorization                                             |
| Next.js         | UI, form state, view composition, typed API client                                | Данъчни/финансови изчисления като source of truth                |
| Django/DRF      | Authentication, authorization, validation, commands/queries, transaction boundary | Директно да изпълнява тежки дълги задачи в request thread        |
| Domain services | Invariants, state transitions, calculations orchestration                         | HTTP-specific branching                                          |
| Worker          | Async generation/import/export/jobs                                               | Да променя domain state без същите permission/invariant services |
| PostgreSQL      | Persistence, constraints, transactions, locking/versioning                        | Бизнес UI логика                                                 |

# **3. Authentication и session contract**

## **3.1 Модел**

v1 използва вътрешни потребители. Няма self-registration. User се създава/активира от администратор. За browser клиента се предпочита server-managed session с Secure, HttpOnly, SameSite cookie; чувствителен bearer token не се съхранява в localStorage.

| **Правило** | **Изискване**                                                                                                      |
|-------------|--------------------------------------------------------------------------------------------------------------------|
| AUTH-01     | VPN достъпът е необходим, но не замества application login.                                                        |
| AUTH-02     | Session cookie: Secure + HttpOnly + SameSite=Lax/Strict според избрания auth flow.                                 |
| AUTH-03     | Session има user_id, company scope, issued_at, expires_at и session_id; roles/permissions се резолват server-side. |
| AUTH-04     | Logout инвалидира session server-side.                                                                             |
| AUTH-05     | Disabled user губи достъп независимо от неприключила cookie/session.                                               |
| AUTH-06     | Login, logout, failed login и permission denial се записват като security/audit events без password/secrets.       |
| AUTH-07     | Password policy и MFA provider могат да се сменят без промяна на domain modules; auth е adapter boundary.          |

## **3.2 Минимални auth endpoints**

| **Метод** | **Endpoint**         | **Цел**                                                                  |
|-----------|----------------------|--------------------------------------------------------------------------|
| POST      | /api/v1/auth/login   | Създава session.                                                         |
| POST      | /api/v1/auth/logout  | Инвалидира текущата session.                                             |
| GET       | /api/v1/auth/me      | Текущ user + roles/permissions/company scope.                            |
| POST      | /api/v1/auth/refresh | Само ако избраният session adapter го изисква; иначе не се имплементира. |

# **4. Authorization: roles, permissions и scope**

<img src="assets/06/media/image2.png" style="width:6.5in;height:0.61429in" />

Role е удобен пакет от permissions; permission е реалната единица за authorization. Endpoint-ите и domain commands проверяват permission, не името на ролята. Така по-късно могат да се добавят нови роли без пренаписване на бизнес кода.

## **4.1 Baseline roles**

| **Роля**   | **Цел**                               | **Примерни права**                                                                                  |
|------------|---------------------------------------|-----------------------------------------------------------------------------------------------------|
| ADMIN      | Оперативно управление и configuration | COURSE_WRITE, PARTICIPANT_WRITE, TRAINER_WRITE, CONTRACT_APPROVE, USER_ADMIN, REPORT_VIEW           |
| ACCOUNTANT | Финансови проверки и compliance       | CALCULATION_APPROVE, PAYOUT_CONFIRM, COMPLIANCE_WRITE, REPORT_VIEW, EXPORT_GENERATE, EXPORT_APPROVE |

## **4.2 Permission namespaces**

| **Namespace** | **Примери**                                                              |
|---------------|--------------------------------------------------------------------------|
| COURSE        | COURSE_READ / COURSE_WRITE / COURSE_ARCHIVE                              |
| PARTICIPANT   | PARTICIPANT_READ / PARTICIPANT_WRITE / PAYMENT_ALLOCATE / REFUND_APPROVE |
| TRAINER       | TRAINER_READ / TRAINER_WRITE / ASSIGNMENT_WRITE / CONTRACT_APPROVE       |
| FINANCE       | CALCULATION_RUN / CALCULATION_APPROVE / PAYOUT_CONFIRM                   |
| COMPLIANCE    | COMPLIANCE_READ / COMPLIANCE_WRITE / COMPLIANCE_EXPORT                   |
| REPORTING     | REPORT_VIEW / EXPORT_GENERATE / EXPORT_APPROVE                           |
| SYSTEM        | USER_ADMIN / SETTINGS_WRITE / AUDIT_READ                                 |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Scope rule<br />
</strong>Всеки business resource е scoped към Company. API никога не приема произволен company_id и после само го доверява; user/session scope се валидира server-side. В v1 може да има една Company, но моделът остава company-scoped.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **5. REST API и versioning conventions**

## **5.1 Base path и naming**

| **Тема**        | **Contract**                                                                                           |
|-----------------|--------------------------------------------------------------------------------------------------------|
| Base path       | /api/v1                                                                                                |
| Resource naming | plural kebab-case nouns: /trainer-assignments, /bank-transactions                                      |
| JSON fields     | snake_case, за да съвпадат с Python/domain naming; generated TS client преобразуване не е задължително |
| Identifiers     | UUID string; business codes са отделни fields и не са primary keys                                     |
| Dates           | YYYY-MM-DD                                                                                             |
| Date-time       | RFC 3339/ISO 8601 с timezone offset или Z; DB timestamptz                                              |
| Money           | decimal string + currency; никога JSON float за authoritative monetary values                          |
| Booleans        | true/false; не 0/1                                                                                     |
| Enums           | UPPER_SNAKE_CASE стабилни API values                                                                   |
| Null            | null означава липса; празен string не замества null                                                    |

## **5.2 HTTP semantics**

| **Метод** | **Употреба**                                                                      | **Success**                              |
|-----------|-----------------------------------------------------------------------------------|------------------------------------------|
| GET       | Read/query; без side effects                                                      | 200                                      |
| POST      | Create resource или domain command                                                | 201 create / 200 command / 202 async job |
| PATCH     | Partial update на editable draft/config resource                                  | 200                                      |
| DELETE    | Само за позволени soft-delete/cancel semantics; не за immutable financial history | 204/200                                  |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Domain commands<br />
</strong>State transitions не се моделират като произволен PATCH на status. Използват command endpoints, напр. POST /trainer-assignments/{id}/accept или /fee-calculations/{id}/approve. Backend проверява preconditions и audit-ва действието.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **6. Standard response, error и validation contract**

## **6.1 Success**

Няма задължителен глобален envelope за единични resources: endpoint връща typed resource DTO. List endpoint използва стандартизиран list envelope с items и pagination metadata.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>{<br />
"items": [ ... ],<br />
"page": 1,<br />
"page_size": 50,<br />
"total": 124,<br />
"has_next": true<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **6.2 Error object**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>{<br />
"error": {<br />
"code": "TRAINER_ASSIGNMENT_INVALID_STATE",<br />
"message": "Assignment cannot be accepted from ACTIVE state.",<br />
"details": {"current_state": "ACTIVE", "required_state": "COMPLETED"},<br />
"field_errors": [],<br />
"request_id": "req_..."<br />
}<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **HTTP** | **Категория**           | **Contract**                                                       |
|----------|-------------------------|--------------------------------------------------------------------|
| 400      | Malformed request       | Невалиден JSON/query/unsupported combination.                      |
| 401      | Unauthenticated         | Няма валидна session.                                              |
| 403      | Forbidden               | Има session, но permission/scope липсва.                           |
| 404      | Not found               | Resource липсва или е извън достъпния scope; без information leak. |
| 409      | Conflict                | State conflict, duplicate, stale version, idempotency mismatch.    |
| 422      | Validation/domain input | Field/business input errors преди transition.                      |
| 429      | Rate limit              | При приложим limit.                                                |
| 500      | Unexpected              | Не се връща stack trace/PII; request_id позволява проследяване.    |

## **6.3 Field validation**

field_errors е масив от {field, code, message}. UI може да показва message, но не трябва да прави business branching по текста; използва code.

# **7. Pagination, filtering, sorting и search**

| **Правило** | **Изискване**                                                                                      |
|-------------|----------------------------------------------------------------------------------------------------|
| PAGE-01     | Default page_size = 50; max = 200 за интерактивни endpoints.                                       |
| PAGE-02     | page е 1-based integer. За много големи/event streams може отделно да се въведе cursor pagination. |
| PAGE-03     | sort=field или sort=-field; само allowlisted indexed fields.                                       |
| PAGE-04     | Filters са explicit query params, напр. status=ACTIVE&course_id=...; неизвестен filter → 422.      |
| PAGE-05     | q е ограничено текстово търсене само в декларирани полета; не е универсален SQL search.            |
| PAGE-06     | List response винаги има total, освен ако endpoint contract изрично декларира cursor mode.         |

| GET /api/v1/trainer-assignments?status=ACTIVE&course_id=\<uuid\>&sort=-created_at&page=1&page_size=50 |
|-------------------------------------------------------------------------------------------------------|

# **8. Idempotency contract**

Idempotency е задължителна за commands, при които повторен HTTP request може да създаде двойно плащане, import, документ, export или state transition. Клиентът изпраща Idempotency-Key; backend съхранява key + actor + route + canonical request hash + result reference.

| **Сценарий**                       | **Idempotency required?** | **Поведение**                                                                         |
|------------------------------------|---------------------------|---------------------------------------------------------------------------------------|
| Create simple draft Course/Trainer | Препоръчително            | Duplicate може да се реши с unique/domain rules.                                      |
| Import bank statement              | Да                        | Същият key/request връща същия ImportRun; транзакциите имат допълнителен fingerprint. |
| Generate contract/document         | Да                        | Не се генерират две „същите“ версии от retry.                                         |
| Approve calculation                | Да                        | Втори retry връща текущия approved result, ако request hash съвпада.                  |
| Confirm payout                     | Да                        | Никога двойно потвърждение/двойна allocation.                                         |
| Generate accounting export         | Да                        | Същият snapshot+profile+key не дублира run.                                           |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Mismatch<br />
</strong>Ако същият Idempotency-Key бъде повторен с различен canonical request body, API връща 409 IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. Optimistic concurrency и transaction boundaries**

## **9.1 Resource version**

Editable aggregate roots имат row_version integer или equivalent version token. GET връща version; PATCH/command изпраща expected_version. Ако междувременно записът е променен, backend връща 409 STALE_RESOURCE_VERSION.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/enrollments/{id}/cancel<br />
{<br />
"expected_version": 7,<br />
"reason": "..."<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **9.2 Transaction rule**

| **Операция**       | **Една DB transaction трябва да включва**                                               |
|--------------------|-----------------------------------------------------------------------------------------|
| State transition   | State update + child record + AuditEvent/outbox entry.                                  |
| Payment allocation | Allocation rows + derived consistency checks + audit.                                   |
| Approval           | Immutable approved snapshot + state change + audit.                                     |
| Async job creation | Job record + outbox/queue intent; worker action не трябва да остане без persistent job. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No external I/O inside long DB transaction<br />
</strong>Генериране на PDF, изпращане към външна услуга или голям file export не се изпълнява, докато database transaction държи locks. Transaction записва намерението/job, worker изпълнява външната работа.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **10. AuditEvent contract**

Audit trail е append-only. Не е application log. Той описва кой потребител/системен job е извършил бизнес значимо действие и върху кой resource.

| **Поле**      | **Тип**           | **Правило**                              |
|---------------|-------------------|------------------------------------------|
| id            | UUID              | PK                                       |
| company_id    | UUID FK           | Required                                 |
| occurred_at   | timestamptz       | Server-generated UTC                     |
| actor_type    | enum              | USER / SYSTEM_JOB                        |
| actor_id      | UUID nullable     | User или Job ID                          |
| action        | varchar enum-like | Напр. TRAINER_CONTRACT_APPROVED          |
| resource_type | varchar           | Entity/aggregate type                    |
| resource_id   | UUID              | Target                                   |
| request_id    | varchar nullable  | Correlation to API request               |
| before_json   | jsonb nullable    | Само allowlisted non-secret fields       |
| after_json    | jsonb nullable    | Само allowlisted non-secret fields       |
| metadata_json | jsonb             | Reason, source, related IDs; без secrets |

## **10.1 Audit задължително за**

- Login/logout/security events.

- Create/update/archive на master data с бизнес значение.

- Всички state transitions.

- Approvals/rejections/cancellations/revisions.

- Payment allocation/reversal/refund/payout confirmation.

- Document generation/versioning.

- Compliance/export generation и delivery.

- Промени в users/roles/permissions/settings.

# **11. Files и GeneratedDocument contract**

## **11.1 Storage model**

Файлът живее в object/filesystem storage; PostgreSQL пази metadata и relation. Пътят/ключът не се конструира от user filename. Download винаги минава през authorized API endpoint или кратко-lived signed URL, ако по-късно се използва object storage.

| **Metadata**          | **Правило**                             |
|-----------------------|-----------------------------------------|
| id                    | UUID                                    |
| company_id            | scope                                   |
| storage_key           | server-generated opaque key             |
| original_filename     | sanitized display metadata              |
| media_type            | allowlisted MIME                        |
| size_bytes            | validated limit                         |
| sha256                | integrity/dedup evidence                |
| document_type         | enum/type code                          |
| template_version      | за generated docs                       |
| source_entity_type/id | traceability                            |
| created_at/by         | audit                                   |
| status                | ACTIVE / SUPERSEDED / DELETED_LOGICALLY |

## **11.2 Upload rules**

- Server-side MIME/extension validation; filename не е доверен MIME source.

- Configurable size limit; default 20 MB за административни файлове, освен ако конкретен import contract изисква друго.

- Никога executable content в application storage path, който web server изпълнява.

- Sensitive file names/contents не се записват в application logs.

- Generated documents са versioned и immutable след финализиране; нова версия supersedes старата.

# **12. BackgroundJob contract**

<img src="assets/06/media/image3.png" style="width:5.8in;height:2.98373in" />

Дълги или повторяеми операции се изпълняват от worker: document generation, bank import processing, accounting export generation, annual packs, heavy reconciliation. API създава persistent BackgroundJob и връща 202 Accepted.

| **Поле**                    | **Contract**                                              |
|-----------------------------|-----------------------------------------------------------|
| id                          | UUID                                                      |
| job_type                    | DOCUMENT_GENERATE / BANK_IMPORT / ACCOUNTING_EXPORT / ... |
| status                      | QUEUED / RUNNING / SUCCEEDED / FAILED / CANCELLED         |
| requested_by                | User ID                                                   |
| request_payload_json        | Sanitized parameters; не secrets                          |
| progress_percent            | 0–100 nullable                                            |
| result_type/result_id       | Pointer към generated resource                            |
| attempt_count               | Increment on retry                                        |
| max_attempts                | Per job policy                                            |
| last_error_code             | Stable code, без stack trace                              |
| created/started/finished_at | timestamps                                                |
| idempotency_key             | ако command го изисква                                    |

## **12.1 Retry**

- Retry само за transient errors. Domain validation failure не се retry-ва.

- Exponential backoff + jitter за външни/transient failures.

- Job handler е idempotent; retry не създава duplicate domain artifacts.

- След max_attempts → FAILED и UI показва error_code + възможност за manual retry при permission.

# **13. Internal events / transactional outbox**

За надеждно стартиране на background work и future integrations се използва transactional outbox pattern: domain transaction записва OutboxEvent в същата DB transaction, worker/dispatcher го обработва след commit. Не е нужен Kafka за v1.

| **Поле**          | **Пример**                                        |
|-------------------|---------------------------------------------------|
| event_type        | TRAINER_ASSIGNMENT_ACCEPTED                       |
| aggregate_type/id | TrainerAssignment / UUID                          |
| payload_version   | 1                                                 |
| payload_json      | IDs и минимални данни; не дублира целия aggregate |
| occurred_at       | UTC                                               |
| processed_at      | nullable                                          |
| attempt_count     | 0..N                                              |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не е публичен event API<br />
</strong>Internal events са implementation contract за надеждност. Те не заменят domain state и не са свободен механизъм за заобикаляне на service/invariant слоя.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **14. Observability и privacy-safe logging**

## **14.1 Request correlation**

Всеки request има request_id. Ако reverse proxy изпрати валиден X-Request-ID, backend може да го използва; иначе генерира нов. request_id се връща в response header и error body, и се записва в logs/audit при приложимост.

## **14.2 Никога в logs**

- Passwords, session cookies, authorization headers, private keys.

- Пълно ЕГН/личен идентификатор.

- Пълен IBAN, когато не е необходим за диагностика; използва се masking.

- Съдържание на договори/декларации и чувствителни uploaded files.

- Пълни request/response bodies за financial/PII endpoints.

## **14.3 Health endpoints**

| **Endpoint**  | **Достъп**                 | **Смисъл**                                                     |
|---------------|----------------------------|----------------------------------------------------------------|
| /health/live  | Internal/VPN               | Process работи; без DB deep dependency.                        |
| /health/ready | Internal/VPN               | API е готово да обслужва: DB/migrations/basic dependencies OK. |
| /metrics      | Само admin/private network | Metrics endpoint ако бъде въведен; не публичен.                |

# **15. OpenAPI и generated TypeScript client**

OpenAPI schema (генерирана от drf-spectacular) е машинно четимият транспортен contract. Next.js не поддържа ръчно дублирани TypeScript interfaces за API DTOs, ако могат да бъдат генерирани от OpenAPI.

1\. DRF serializers (отделни input/output serializers) дефинират API DTO contract.

2\. OpenAPI schema се генерира в CI.

3\. TypeScript client/types се генерират в frontend/lib/api-client.

4\. Frontend imports generated client вместо да пише raw fetch към произволни endpoints.

5\. CI fail-ва при неcommit-нат/несинхронизиран generated client, ако repository policy го изисква.

6\. Breaking API change изисква нов major API path/version или координирана migration според compatibility policy.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Domain model ≠ API DTO<br />
</strong>Django model instance не се сериализира директно като публичен API model (`fields = '__all__'` е забранено). API DTOs контролират какво се разкрива и позволяват domain/database schema да се развиват независимо.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **16. Compatibility и change policy**

| **Промяна**                         | **Съвместимост**                | **Правило**                                                        |
|-------------------------------------|---------------------------------|--------------------------------------------------------------------|
| Добавяне на optional response field | Backward compatible             | Позволено в /v1.                                                   |
| Добавяне на нов enum value          | Потенциално breaking за clients | Клиентът трябва да има unknown fallback; промяната се документира. |
| Премахване/rename на field          | Breaking                        | Не в /v1 без deprecation/migration.                                |
| Промяна money/date semantics        | Breaking                        | Нова API contract версия.                                          |
| Нова permission                     | Може да промени access          | Изисква migration на role-permission mapping.                      |
| Error message text                  | Не е contract                   | Може да се променя; error.code е contract.                         |
| Error code semantics                | Contract                        | Промяна само контролирано и с тестове.                             |

# **17. Shared endpoints baseline**

| **Area** | **Endpoints / purpose**                                                  |
|----------|--------------------------------------------------------------------------|
| Auth     | POST /auth/login; POST /auth/logout; GET /auth/me                        |
| Users    | GET/POST /users; PATCH /users/{id}; role assignment commands             |
| Files    | POST /files (ако upload е нужен); GET /files/{id}/download; metadata GET |
| Jobs     | GET /jobs/{id}; GET /jobs; POST /jobs/{id}/retry при permission          |
| Audit    | GET /audit-events с filters; read-only                                   |
| Health   | /health/live; /health/ready                                              |

# **18. Security headers и web contract**

- HTTPS only. Caddy пренасочва/не обслужва plaintext application traffic според environment policy.

- CSRF protection за cookie-authenticated state-changing requests; SameSite cookie не е единствената защита, ако flow изисква допълнителен token/origin validation.

- CORS по подразбиране не е нужен при same-origin admin app; не се разрешава wildcard origin с credentials.

- Content-Security-Policy, X-Content-Type-Options, Referrer-Policy и frame protection се задават централизирано.

- Frontend никога не показва stack traces или raw DB/API exceptions.

- Sensitive fields могат да се mask-ват в list screens и да се reveal-ват само при изрично право/действие.

# **19. Testing contract**

## **19.1 Shared automated tests**

| **Test area**  | **Минимум**                                                                   |
|----------------|-------------------------------------------------------------------------------|
| Authentication | valid login/logout; disabled user; expired session; cookie security config    |
| Authorization  | allow/deny matrix; cross-company scope denial; 404/403 leak policy            |
| Errors         | stable error envelope; request_id; field_errors; no stack trace               |
| Idempotency    | same key same request; same key different request → 409; concurrent duplicate |
| Concurrency    | stale expected_version → 409; no lost update                                  |
| Files          | MIME/size validation; unauthorized download; sha256 metadata                  |
| Jobs           | success; transient retry; permanent failure; duplicate handler idempotency    |
| Audit          | critical commands create correct event; secret/PII not captured               |
| OpenAPI        | schema generation and TypeScript client compile                               |

## **19.2 Acceptance gates**

- Нито един Process A/B/C command endpoint не въвежда собствен различен error envelope.

- Всички критични financial/state commands имат idempotency/concurrency policy.

- Permission checks са server-side и покрити с tests.

- API docs/OpenAPI се генерират автоматично и съответстват на runtime routes.

- Logs са проверени за leakage на secrets/ЕГН/IBAN/session data.

- Background jobs могат да бъдат наблюдавани и retry-вани без duplicate artifact.

# **20. Препоръчителен ред за имплементация**

1\. Създаване на shared Django/DRF application foundation: request_id middleware, settings, DB конфигурация, DRF exception handler mapping.

2\. Authentication (Django built-in auth + sessions) + /auth/me.

3\. RBAC/Permission classes (DRF) и company scoping.

4\. Common error/validation schemas.

5\. Base service transaction pattern (`transaction.atomic`) + row_version/lock_version concurrency helper.

6\. Idempotency store + view mixin/decorator за command endpoints.

7\. AuditEvent service и security audit events.

8\. File metadata/storage adapter + authorized download.

9\. BackgroundJob + worker execution contract + transactional outbox.

10\. Pagination/filter/sort helpers.

11\. OpenAPI generation + TypeScript client package.

12\. Health/readiness/structured logging.

13\. Едва след това Process B/A/C endpoints да стъпят върху тези primitives.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Implementation rule<br />
</strong>Process modules не трябва да копират тези primitives. Например Process B не създава свой idempotency table или собствен error mapper; използва shared application layer.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **21. Definition of Done за 06**

| **ID**     | **Критерий**                                                                                           |
|------------|--------------------------------------------------------------------------------------------------------|
| SAC-DOD-01 | API /v1 има еднакви naming/date/money conventions и един error contract.                               |
| SAC-DOD-02 | Authentication + permission + company scope се проверяват server-side.                                 |
| SAC-DOD-03 | Shared command infrastructure поддържа idempotency и optimistic concurrency.                           |
| SAC-DOD-04 | Audit trail и request correlation работят от първите business slices.                                  |
| SAC-DOD-05 | Files и jobs имат persistent metadata/status и authorization.                                          |
| SAC-DOD-06 | OpenAPI генерира compile-able TypeScript client.                                                       |
| SAC-DOD-07 | Security tests доказват липса на public resource access без VPN/app auth assumptions.                  |
| SAC-DOD-08 | Process A/B/C могат да бъдат имплементирани без да дефинират нови cross-cutting transport conventions. |

# **22. Следващи технически спецификации**

След 06 приложението има достатъчно дефиниран общ application contract. Следващите документи трябва да превърнат архитектурните решения в реална инфраструктура и schema/API artifacts.

- 07 — DATABASE SCHEMA & MIGRATIONS — PostgreSQL tables, indexes, constraints, enums, migration strategy и seed data.

- 08 — API SPECIFICATION — Конкретни endpoints/DTOs за Core + Process B/A/C върху правилата от 06.

- 09 — SECURITY & OPERATIONS — VPN/application security, secrets, backup/restore, logging и incident basics.

- 10 — DEPLOYMENT / DOCKER — Dockerfiles, Compose, staging/prod, Caddy, volumes, deploy/rollback.

- 11 — TEST PLAN — Cross-process test matrix, fixtures, integration/E2E и release gates.
