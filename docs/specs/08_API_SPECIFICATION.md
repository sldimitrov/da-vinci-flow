**08 — API SPECIFICATION**

**REST/OpenAPI contract for Core, Process A, Process B and Process C**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                                                 |
|----------------------|----------------------------------------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                                                          |
| Статус               | Implementation baseline за Django REST Framework / OpenAPI (drf-spectacular)                                                                                                   |
| Дата                 | 23.09.2026                                                                                                                                   |
| Родителски документи | 01 Architecture; 02 Domain Model; 03 Process B; 04 Process A; 05 Process C; 06 Shared Application Contracts; 07 Database Schema & Migrations |
| Base path            | /api/v1                                                                                                                                      |
| Transport            | HTTPS през private/VPN access; JSON REST; OpenAPI 3.x                                                                                        |
| Backend              | Django / DRF (Python); DRF serializers като DTOs; application/domain services; Django ORM/PostgreSQL                                                          |
| Принцип              | Domain model ≠ API DTO. State transitions са commands, не PATCH на status.                                                                   |
| Цел                  | След приемане на 08 могат да се имплементират DRF views/viewsets, serializers (DTOs), service interfaces и generated TypeScript client.                        |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>Canonical API source of truth</strong></p>
<p>08 консолидира endpoint delta-ите от 03/04/05 и transport правилата от 06 върху persistence модела от 07. При различни alias-и в по-старите документи този документ задава каноничния public path; бизнес семантиката на процесите не се променя.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 1. Цел, обхват и приоритет

Този документ определя публичния вътрешен REST API на административното приложение. Той е договорът между Next.js клиента и Django/DRF backend-а и е вход към автоматично генериран OpenAPI документ и TypeScript client.

| **Приоритет** | **Източник**                                                |
|---------------|-------------------------------------------------------------|
| 1             | 01 — архитектурни граници и deployment model                |
| 2             | 02 + 07 — entities, persistence и integrity                 |
| 3             | 03/04/05 — business behavior и state transitions            |
| 4             | 06 — shared transport/application contracts                 |
| 5             | 08 — canonical endpoints, DTOs, status codes и operationIds |

- API е internal application API; няма public/course-participant API и няма trainer portal API.

- Backend е единствен source of truth за authorization, status transitions, money calculations, control totals и document/export orchestration.

- Django model instances никога не се сериализират директно към клиента.

- Няма endpoint, който позволява произволен PATCH на financial/compliance status.

# 2. API topology и request lifecycle

<img src="assets/08/media/image3.png" style="width:7.2in;height:0.59943in" />

| **Стъпка**              | **Задължение**                                                                    |
|-------------------------|-----------------------------------------------------------------------------------|
| 1\. Network             | Заявката достига приложението само през разрешения VPN/private path и HTTPS.      |
| 2\. Session             | Django/DRF (SessionAuthentication) валидира session cookie и user status.                                    |
| 3\. Authorization       | Permission + company scope се проверяват преди business load/mutation.            |
| 4\. DTO validation      | DRF serializers валидират syntax/shape; money/date/enums следват 06.                      |
| 5\. Application service | Command/query handler зарежда aggregate/read model.                               |
| 6\. Domain              | Проверяват се invariants и разрешен state transition.                             |
| 7\. Persistence         | Mutation + child records + AuditEvent + outbox/job intent се commit-ват атомарно. |
| 8\. Response            | DTO response; no secret fields; request_id за correlation.                        |

# 3. Общ HTTP/JSON contract

| **Тема**        | **Contract**                                                        |
|-----------------|---------------------------------------------------------------------|
| Base path       | /api/v1                                                             |
| Resource naming | plural kebab-case nouns                                             |
| JSON fields     | snake_case                                                          |
| ID              | UUID string; business code е отделно поле                           |
| Date            | YYYY-MM-DD                                                          |
| Date-time       | RFC 3339 с timezone/Z                                               |
| Money           | decimal string + ISO 4217 currency; никога authoritative JSON float |
| Enum            | UPPER_SNAKE_CASE                                                    |
| Null            | null = липса; empty string не замества null                         |
| Content-Type    | application/json; upload endpoints използват multipart/form-data    |
| Accept          | application/json; download връща конкретен MIME                     |

## 3.1 Standard headers

| **Header**      | **Кога**                                                   | **Правило**                                                                      |
|-----------------|------------------------------------------------------------|----------------------------------------------------------------------------------|
| Idempotency-Key | Mutating command, import/generate/approve/reconcile/export | Required когато endpoint catalog го маркира; max 128 chars.                      |
| If-Match        | PATCH или command с optimistic concurrency                 | Стойност от resource version/ETag; при несъвпадение 409 VERSION_CONFLICT.        |
| X-Request-ID    | Optional client correlation                                | Ако липсва, server генерира; винаги присъства в error payload и response header. |
| Content-Type    | Body requests                                              | application/json, освен file upload.                                             |

## 3.2 Success и list envelopes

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

| **Метод**                      | **Success**  |
|--------------------------------|--------------|
| GET                            | 200          |
| POST create                    | 201          |
| POST command                   | 200          |
| POST async                     | 202 + JobRef |
| PATCH                          | 200          |
| DELETE allowed config relation | 204          |

# 4. Authentication, authorization и company scope

| **Method** | **Endpoint**         | **Permission**    | **Success** | **Purpose**                                         |
|------------|----------------------|-------------------|-------------|-----------------------------------------------------|
| POST       | /api/v1/auth/login   | Public inside VPN | 200         | Create application session.                         |
| POST       | /api/v1/auth/logout  | Authenticated     | 204         | Revoke current session server-side.                 |
| GET        | /api/v1/auth/me      | Authenticated     | 200         | Current user + roles + permissions + company scope. |
| GET        | /api/v1/company      | Authenticated     | 200         | The user's company + document signatory settings (added 2026-10-24). |
| PATCH      | /api/v1/company      | SETTINGS_WRITE    | 200         | Change the signatory, title, place of signing, notification e-mail (added 2026-10-24). |
| POST       | /api/v1/auth/refresh | Authenticated     | 200         | Само ако избраният session adapter го изисква.      |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>Scope rule</strong></p>
<p>Business endpoints не приемат trusted company_id от browser-а. Company scope се извежда от session и се налага server-side. Resource извън scope се държи като not-found според leak policy.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Role**   | **Baseline**                                                                      |
|------------|-----------------------------------------------------------------------------------|
| ADMIN      | Оперативно управление, trainers, courses, participants, approvals, configuration. |
| ACCOUNTANT | Financial checks, calculations, payouts, compliance, reporting/exports.           |

# 5. Common DTO primitives

| **DTO**           | **Fields / semantics**                                                |
|-------------------|-----------------------------------------------------------------------|
| Money             | {"amount":"4000.00","currency":"EUR"}                                 |
| ResourceRef       | {"id":"\<uuid\>","code":"TAS-2026-0012"} — code optional by resource. |
| VersionedResource | id + lock_version + updated_at.                                       |
| JobRef            | {"job_id":"\<uuid\>","status":"QUEUED"}                               |
| FileRef           | id, original_filename, media_type, size_bytes, sha256, status.        |
| DocumentRef       | id, document_type, version_no, status, file_id, generated_at.         |
| AuditActor        | actor_type, actor_id, full_name when resolvable.                      |

## 5.1 Error envelope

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
"details": {"current_state":"ACTIVE","required_state":"COMPLETED"},<br />
"field_errors": [],<br />
"request_id": "req_..."<br />
}<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **HTTP** | **Употреба**                                          |
|----------|-------------------------------------------------------|
| 400      | Malformed request / unsupported parameter combination |
| 401      | No valid session                                      |
| 403      | Permission missing                                    |
| 404      | Not found or outside scope                            |
| 409      | State/duplicate/version/idempotency conflict          |
| 422      | Field/domain input validation                         |
| 429      | Rate limit where enabled                              |
| 500      | Unexpected; no stack/PII                              |

# 6. Endpoint namespaces и canonical path policy

<img src="assets/08/media/image4.png" style="width:6.8in;height:1.14167in" />

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>Alias cleanup before implementation</strong></p>
<p>В 03 command table се срещат кратки alias-и като /assignments/{id}/...; 08 канонизира всички като /trainer-assignments/{id}/.... Alias route-и не се имплементират, защото кодът още не е released и backward compatibility не е нужна.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 7. Core API: users, roles, courses, files, jobs, audit

| **Method** | **Path**                    | **Permission**           | **Idempotency** | **Success** | **Purpose**                                       |
|------------|-----------------------------|--------------------------|-----------------|-------------|---------------------------------------------------|
| GET        | /users                      | USER_ADMIN               | —               | 200         | List users.                                       |
| POST       | /users                      | USER_ADMIN               | Recommended     | 201         | Create user.                                      |
| GET        | /users/{id}                 | USER_ADMIN               | —               | 200         | User detail.                                      |
| PATCH      | /users/{id}                 | USER_ADMIN               | —               | 200         | Update mutable user fields; If-Match.             |
| GET        | /roles                      | USER_ADMIN               | —               | 200         | Role catalog.                                     |
| GET        | /permissions                | USER_ADMIN               | —               | 200         | Permission catalog.                               |
| POST       | /users/{id}/roles/{role_id} | USER_ADMIN               | Required        | 201         | Assign role relation.                             |
| DELETE     | /users/{id}/roles/{role_id} | USER_ADMIN               | —               | 204         | Remove role relation.                             |
| GET        | /courses                    | COURSE_READ              | —               | 200         | List/filter courses.                              |
| POST       | /courses                    | COURSE_WRITE             | Recommended     | 201         | Create course DRAFT.                              |
| GET        | /courses/{id}               | COURSE_READ              | —               | 200         | Course detail.                                    |
| PATCH      | /courses/{id}               | COURSE_WRITE             | —               | 200         | Edit mutable course metadata with If-Match.       |
| POST       | /courses/{id}/open            | COURSE_WRITE             | —               | 200         | DRAFT → OPEN.                                     |
| POST       | /courses/{id}/start           | COURSE_WRITE             | —               | 200         | OPEN → ACTIVE.                                    |
| POST       | /courses/{id}/complete        | COURSE_WRITE             | —               | 200         | ACTIVE → COMPLETED.                               |
| POST       | /courses/{id}/cancel          | COURSE_WRITE             | —               | 200         | DRAFT/OPEN → CANCELLED; `reason` required.        |
| POST       | /courses/{id}/archive         | COURSE_ARCHIVE           | —               | 200         | COMPLETED/CANCELLED → ARCHIVED.                   |
| POST       | /files                      | Scoped upload permission | Required        | 201/202     | Upload/scan metadata; async if processing needed. |
| GET        | /files/{id}                 | Scoped read              | —               | 200         | File metadata.                                    |
| GET        | /files/{id}/download        | Scoped read              | —               | 200         | Authorized binary download.                       |
| GET        | /jobs                       | Scoped                   | —               | 200         | List jobs.                                        |
| GET        | /jobs/{id}                  | Scoped                   | —               | 200         | Job status/result.                                |
| POST       | /jobs/{id}/retry            | SYSTEM/area permission   | Required        | 202         | Retry eligible failed job.                        |
| GET        | /audit-events               | AUDIT_READ               | —               | 200         | Read-only filtered audit trail. Built 2026-11-12: filters `action` (comma list), `resource_type`, `resource_id`, `actor_id`, `date_from`, `date_to`; paginated; each row has `actor_name`. |
| GET        | /health/live                | Internal/VPN             | —               | 200         | Liveness.                                         |
| GET        | /health/ready               | Internal/VPN             | —               | 200/503     | Readiness.                                        |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>Course status note</strong></p>
<p>Course status flow decided 2026-10-09 (see 02, Course): DRAFT → OPEN → ACTIVE → COMPLETED → ARCHIVED; DRAFT/OPEN → CANCELLED (reason required) → ARCHIVED. Forward only, manual (dates do not block), an ACTIVE course cannot be cancelled. Transitions are command endpoints (POST /courses/{id}/open, /start, /complete, /cancel, /archive); PATCH never changes status. Invalid transition → 409 COURSE_INVALID_STATE. The course detail returns allowed_actions.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 8. Process B API — обучители, договори, хонорари и compliance

| **Method** | **Path**                                         | **Permission**      | **Idemp.** | **Success** | **Purpose**                                  |
|------------|--------------------------------------------------|---------------------|------------|-------------|----------------------------------------------|
| GET        | /trainers                                        | TRAINER_READ        | No         | 200         | List/filter trainers                         |
| GET        | /trainers/export                                 | TRAINER_READ        | No         | 200         | The filtered list as .xlsx (same filters, all rows, ЕГН/IBAN masked, `EXPORT_DOWNLOADED` audit) (added 2026-10-30) |
| POST       | /trainers                                        | TRAINER_WRITE       | Rec.       | 201         | Create trainer                               |
| GET        | /trainers/{id}                                   | TRAINER_READ        | No         | 200         | Trainer detail                               |
| PATCH      | /trainers/{id}                                   | TRAINER_WRITE       | No         | 200         | Update mutable master data                   |
| GET        | /trainer-assignments                             | TRAINER_READ        | No         | 200         | List/filter assignments                      |
| POST       | /trainer-assignments                             | ASSIGNMENT_WRITE    | Req.       | 201         | Create DRAFT assignment                      |
| GET        | /trainer-assignments/{id}                        | TRAINER_READ        | No         | 200         | Assignment workspace read model              |
| PATCH      | /trainer-assignments/{id}                        | ASSIGNMENT_WRITE    | No         | 200         | Change `fee_share_percent` until the fee is approved (added 2026-10-30, ADR-0002) |
| POST       | /trainer-assignments/{id}/contracts              | ASSIGNMENT_WRITE    | Req.       | 201         | Create DRAFT contract version from the approved calculation; CALCULATED→CONTRACT_READY (ADR-0002) |
| POST       | /contracts/{id}/generate                         | ASSIGNMENT_WRITE    | Req.       | 202         | Generate contract document job               |
| POST       | /contracts/{id}/sign                             | CONTRACT_APPROVE    | Req.       | 200         | Lock signed contract; assignment→CONTRACTED  |
| GET        | /contracts/{id}/document                         | TRAINER_READ        | No         | 200         | Proof of concept: the contract DOCX filled from the data, generated on request and not stored (added 2026-10-20; spec 10 §15 replaces it) |
| POST       | /trainer-assignments/{id}/insurance-declarations | ASSIGNMENT_WRITE    | Req.       | 201         | Create declaration version + service months  |
| POST       | /insurance-declarations/{id}/confirm             | COMPLIANCE_WRITE    | Req.       | 200         | Confirm/lock declaration                     |
| PATCH      | /insurance-declarations/{id}                     | ASSIGNMENT_WRITE    | No         | 200         | Save answers on a DRAFT (declaration fields + months by period_month) (added 2026-10-21) |
| GET        | /insurance-declarations/{id}/document            | COMPLIANCE_READ     | No         | 200         | Proof of concept: form 02 filled from the data as DOCX, not stored (added 2026-10-21) |
| POST       | /trainer-assignments/{id}/tax-instructions       | COMPLIANCE_WRITE    | Req.       | 201         | Create tax instruction                       |
| POST       | /tax-instructions/{id}/confirm                   | COMPLIANCE_WRITE    | Req.       | 200         | Confirm instruction                          |
| POST       | /trainer-assignments/{id}/activate               | ASSIGNMENT_WRITE    | Req.       | 200         | DRAFT→ACTIVE, no contract needed (ADR-0002)  |
| POST       | /trainer-assignments/{id}/complete               | ASSIGNMENT_WRITE    | Req.       | 200         | ACTIVE→COMPLETED                             |
| POST       | /trainer-assignments/{id}/cancel                 | ASSIGNMENT_WRITE    | Req.       | 200         | DRAFT→CANCELLED (only before the course runs, ADR-0002); `reason` required (added 2026-10-14, spec 03 §7.3) |
| POST       | /trainer-assignments/{id}/acceptances            | ASSIGNMENT_WRITE    | Req.       | 201         | Create DRAFT acceptance                      |
| POST       | /acceptances/{id}/finalize                       | ASSIGNMENT_WRITE    | Req.       | 200/202     | Finalize + protocol; assignment→ACCEPTED     |
| GET        | /acceptances/{id}/document                       | TRAINER_READ        | No         | 200         | Proof of concept: protocol 03 filled from the data as DOCX, not stored (added 2026-10-30) |
| POST       | /trainer-assignments/{id}/calculations           | CALCULATION_RUN     | Req.       | 201         | Create DRAFT fee calculation                 |
| POST       | /calculations/{id}/approve                       | CALCULATION_APPROVE | Req.       | 200         | Approve/lock; assignment→CALCULATED          |
| GET        | /legal-rule-sets                                 | REPORT_VIEW         | No         | 200         | Versioned legal rule sets (added 2026-11-03, ADR-0003) |
| GET        | /legal-rule-sets/{id}                            | REPORT_VIEW         | No         | 200         | One version with its parameters and allowed actions |
| PATCH      | /legal-rule-sets/{id}                            | SETTINGS_WRITE      | No         | 200         | Edit a DRAFT (dates, parameters, source notes) |
| POST       | /legal-rule-sets/{id}/new-version                | SETTINGS_WRITE      | No         | 201         | DRAFT copy of the latest version of the code |
| POST       | /legal-rule-sets/{id}/activate                   | CALCULATION_APPROVE | No         | 200         | DRAFT→ACTIVE; previous ACTIVE of the code→RETIRED |
| POST       | /trainer-assignments/{id}/mark-paid              | PAYOUT_CONFIRM      | No         | 200         | MVP (ADR-0004, 2026-11-12): CONTRACTED→PAID with `paid_on` (not in the future, 422 PAID_ON_IN_FUTURE) |
| POST       | /trainer-assignments/{id}/undo-payment           | PAYOUT_CONFIRM      | No         | 200         | MVP (ADR-0004): PAID→CONTRACTED; `reason` required |
| POST       | /trainer-assignments/{id}/mark-reported          | COMPLIANCE_WRITE    | No         | 200         | MVP (ADR-0004): PAID→REPORTED |
| POST       | /compliance/mark-reported                        | COMPLIANCE_WRITE    | No         | 200         | MVP (ADR-0004): `{month}` → every PAID fee of the month's D1 / D6 becomes REPORTED; `{marked_count}`; repeating marks 0 |
| POST       | /trainer-assignments/{id}/payout                 | CALCULATION_APPROVE | Req.       | 201         | Later (not in the MVP, ADR-0004): Create PLANNED payout |
| POST       | /payouts/{id}/approve                            | PAYOUT_CONFIRM      | Req.       | 200         | Later (ADR-0004): Approve payout; assignment→READY_FOR_PAYMENT |
| POST       | /payouts/{id}/reconcile                          | PAYOUT_CONFIRM      | Req.       | 200         | Later (ADR-0004): Link OUT bank tx; payout PAID |
| GET        | /compliance/export?report_type=D1\|D6&month=YYYY-MM | COMPLIANCE_READ  | No         | 200         | MVP (UC-B9, added 2026-11-05): D1 / D6 of the approved calculations with a payment in the month (actual `paid_on` once marked paid, planned until then — ADR-0004), filled in on the official NAP forms (образец 1 / 6) as .xlsx with a „Данни“ sheet; D1 has the full ЕГН / ЛНЧ; 409 COMPLIANCE_COMPONENT_UNMAPPED when a contribution has no box on the form; audited (EXPORT_DOWNLOADED) |
| GET        | /compliance/export/preview?month=YYYY-MM         | COMPLIANCE_READ     | No         | 200         | MVP (UC-B9, added 2026-11-12): the fees the month's D1 / D6 export includes (same selection), with the service months (one D1 form each), payment date, contract signed and the D1 / D6 counts; no personal number, not audited |
| POST       | /compliance/build                                | COMPLIANCE_WRITE    | Req.       | 200/201     | Idempotent batch builder                     |
| POST       | /compliance/{id}/ready                           | COMPLIANCE_WRITE    | Req.       | 200         | Validate/lock payload                        |
| POST       | /compliance/{id}/submit-record                   | COMPLIANCE_WRITE    | Req.       | 200         | Record external submission/ref               |
| POST       | /compliance/{id}/result                          | COMPLIANCE_WRITE    | Req.       | 200         | Record ACCEPTED/REJECTED                     |
| POST       | /trainer-assignments/{id}/close-reported         | COMPLIANCE_WRITE    | Req.       | 200         | PAID→REPORTED when guards pass               |

## 8.1 Key Process B request DTOs

| **Operation**               | **Request DTO — canonical fields**                                                                              |
|-----------------------------|-----------------------------------------------------------------------------------------------------------------|
| CreateTrainer               | first_name, middle_name?, last_name, personal_id, address, email?, phone?, payout_iban                          |
| UpdateTrainer               | expected_version, editable fields only; personal_id/payout_iban only with explicit permission and revalidation  |
| CreateAssignment            | trainer_id, course_id, assignment_label?, service_start_date, service_end_date, notes?                          |
| CreateContract              | expected_version, payment_due_days; the gross fee comes from the approved calculation (ADR-0002)                |
| SignContract                | expected_assignment_version, signature_evidence_file_id? / generated_document_id, signed_at                     |
| ConfirmInsuranceDeclaration | expected_assignment_version, declared_at, months\[\] with period_month + declared facts                         |
| ConfirmTaxInstruction       | expected_assignment_version, self_insured_declared, q4_withholding_requested, declared_at                       |
| FinalizeAcceptance          | expected_assignment_version, acceptance_date, result (ACCEPTED/ACCEPTED_WITH_REMARKS/REJECTED), delivered_volume?, activities?, remarks (required unless ACCEPTED) |
| CalculateFee                | expected_assignment_version; gross_override? + override_reason (ADR-0002); planned_payment_date?, month_amounts[]? + allocation_reason (ADR-0003) |
| ApproveCalculation          | expected_assignment_version, expected_calculation_version, approval_note?                                       |
| ApprovePayout               | expected_assignment_version, expected_calculation_id, payout_iban confirmation/snapshot                         |
| ReconcilePayout             | expected_assignment_version, bank_transaction_id                                                                |
| Compliance result           | expected_version, external_reference/response_summary/status as required                                        |

# 9. Process A API — курсисти и приходи

| **Method** | **Path**                            | **Permission**    | **Idemp.** | **Success** | **Purpose**                              |
|------------|-------------------------------------|-------------------|------------|-------------|------------------------------------------|
| GET        | /participants                       | PARTICIPANT_READ  | No         | 200         | Search/list participants                 |
| GET        | /participants/export                | PARTICIPANT_READ  | No         | 200         | The filtered list as .xlsx (same filters, all rows, `EXPORT_DOWNLOADED` audit) (added 2026-10-30) |
| POST       | /participants                       | PARTICIPANT_WRITE | Rec.       | 201         | Create participant                       |
| GET        | /participants/{id}                  | PARTICIPANT_READ  | No         | 200         | Participant detail                       |
| PATCH      | /participants/{id}                  | PARTICIPANT_WRITE | No         | 200         | Update participant master                |
| GET        | /payers                             | PARTICIPANT_READ  | No         | 200         | Search/list payers (added 2026-10-11)    |
| POST       | /payers                             | PARTICIPANT_WRITE | Rec.       | 201         | Create external payer                    |
| GET        | /payers/{id}                        | PARTICIPANT_READ  | No         | 200         | Payer detail                             |
| PATCH      | /payers/{id}                        | PARTICIPANT_WRITE | No         | 200         | Update payer                             |
| GET        | /enrollments                        | PARTICIPANT_READ  | No         | 200         | List; filter course_id/participant_id/status (added 2026-10-11); q, payment_status, overdue (added 2026-10-20) |
| POST       | /enrollments                        | PARTICIPANT_WRITE | Req.       | 201         | Create DRAFT enrollment                  |
| GET        | /enrollments/{id}                   | PARTICIPANT_READ  | No         | 200         | Enrollment workspace payload             |
| POST       | /enrollments/{id}/price             | PARTICIPANT_WRITE | Req.       | 200         | Set price snapshot                       |
| POST       | /enrollments/{id}/payment-plan      | PARTICIPANT_WRITE | Req.       | 201         | Create installments atomically           |
| POST       | /enrollments/{id}/activate          | PARTICIPANT_WRITE | Req.       | 200         | DRAFT→ACTIVE                             |
| POST       | /enrollments/{id}/payments          | PAYMENT_ALLOCATE  | Req.       | 201         | MVP: confirm received installments by hand (added 2026-10-11) |
| POST       | /bank-imports                       | PAYMENT_ALLOCATE  | Req.       | 202         | Import bank statement as async job/batch |
| GET        | /bank-transactions                  | PAYMENT_ALLOCATE  | No         | 200         | Reconciliation queue/search              |
| GET        | /bank-transactions/{id}/suggestions | PAYMENT_ALLOCATE  | No         | 200         | Matching suggestions                     |
| POST       | /bank-transactions/{id}/allocations | PAYMENT_ALLOCATE  | Req.       | 201         | Confirm allocation                       |
| POST       | /payment-allocations/{id}/reverse   | PAYMENT_ALLOCATE  | Req.       | 201         | Create reversal record                   |
| POST       | /enrollments/{id}/sales-documents   | Scoped finance    | Req.       | 201/202     | Create/generate sales document           |
| POST       | /sales-documents/{id}/finalize      | Scoped finance    | Req.       | 200         | Finalize document                        |
| POST       | /enrollments/{id}/cancellations     | PARTICIPANT_WRITE | Req.       | 201         | Start cancellation                       |
| POST       | /cancellations/{id}/approve         | REFUND_APPROVE    | Req.       | 200         | Approve settlement                       |
| POST       | /refunds/{id}/approve               | REFUND_APPROVE    | Req.       | 200         | Approve refund                           |
| POST       | /refunds/{id}/reconcile             | REFUND_APPROVE    | Req.       | 200         | Link outgoing bank transaction           |
| POST       | /enrollments/{id}/close             | PARTICIPANT_WRITE | Req.       | 200         | ACTIVE→CLOSED when guards pass           |

## 9.1 Key Process A request DTOs

| **Operation**       | **Request DTO — canonical fields**                                                                |
|---------------------|---------------------------------------------------------------------------------------------------|
| CreateParticipant   | first_name, middle_name?, last_name, email?, phone?; minimum PII only                             |
| CreatePayer         | payer_type, display_name, identifier? and billing fields only when required                       |
| CreateEnrollment    | course_id, participant_id, payer_mode/payer_id?, notes?                                           |
| SetPrice            | expected_version, list_price_snapshot, discount_amount, agreed_price, currency, reason?           |
| CreatePaymentPlan   | expected_version, plan_type, installments:\[{due_date, amount}\]                                  |
| ActivateEnrollment  | expected_version                                                                                  |
| BankImport          | multipart file + bank_account_id + parser/profile code                                            |
| CreateAllocation    | enrollment_id, installment_id?, amount, expected transaction/reconciliation version if applicable |
| ReverseAllocation   | reason                                                                                            |
| StartCancellation   | expected_version, reason                                                                          |
| ApproveCancellation | retained_amount, refund_amount, settlement_note                                                   |
| ApproveRefund       | amount, currency, destination snapshot/reference                                                  |
| ReconcileRefund     | bank_transaction_id                                                                               |
| CloseEnrollment     | expected_version                                                                                  |

# 10. Process C API — фирмени отчети и счетоводни експорти

| **Method** | **Path**                               | **Permission**         | **Idemp.** | **Success** | **Purpose**                         |
|------------|----------------------------------------|------------------------|------------|-------------|-------------------------------------|
| GET        | /company/dashboard                     | REPORT_VIEW            | No         | 200         | Operational KPI projection          |
| GET        | /home/action-queues                    | signed in              | No         | 200         | Home dashboard (spec 12 §7.1): counts of work needing a person; each block only for areas the user may read (added 2026-10-20) |
| GET        | /company/reports/courses               | REPORT_VIEW            | No         | 200         | Course operational summary          |
| GET        | /company/reports/reconciliation        | REPORT_VIEW            | No         | 200         | Reconciliation projection           |
| POST       | /reporting-periods                     | REPORT_PERIOD_CREATE   | Req.       | 201         | Create OPEN period                  |
| POST       | /reporting-periods/{id}/prepare-review | REPORT_PERIOD_REVIEW   | Req.       | 200/202     | Build cutoff/snapshot/issues        |
| POST       | /reporting-periods/{id}/lock           | ACCOUNTING_APPROVE     | Req.       | 200         | Lock approved snapshot              |
| POST       | /reporting-periods/{id}/reopen         | REPORT_PERIOD_REVIEW   | Req.       | 200         | REVIEW→OPEN                         |
| POST       | /reporting-periods/{id}/revisions      | ACCOUNTING_APPROVE     | Req.       | 201         | New revision from LOCKED            |
| GET        | /reporting-periods/{id}/control-totals | REPORT_VIEW            | No         | 200         | Totals by section/currency          |
| GET        | /reconciliation-issues                 | REPORT_VIEW            | No         | 200         | List/filter issues                  |
| POST       | /reconciliation-issues/{id}/resolve    | RECONCILIATION_RESOLVE | Req.       | 200         | Resolve issue                       |
| POST       | /reconciliation-issues/{id}/waive      | RECONCILIATION_WAIVE   | Req.       | 200         | Waive with reason                   |
| GET        | /accounting-export-profiles            | EXPORT_GENERATE        | No         | 200         | List profiles                       |
| POST       | /accounting-export-runs                | EXPORT_GENERATE        | Req.       | 201         | Create DRAFT run                    |
| POST       | /accounting-export-runs/{id}/validate  | EXPORT_GENERATE        | Req.       | 200         | Validate source/profile/snapshot    |
| POST       | /accounting-export-runs/{id}/generate  | EXPORT_GENERATE        | Req.       | 202         | Async file generation               |
| POST       | /accounting-export-runs/{id}/deliver   | EXPORT_APPROVE         | Req.       | 200         | Mark delivered                      |
| GET        | /accounting-export-runs/{id}/download  | EXPORT_GENERATE        | No         | 200         | Authorized file download            |
| POST       | /annual-packs                          | REPORT_VIEW            | Req.       | 202         | Generate annual operational package |

## 10.1 Key Process C request DTOs

| **Operation**             | **Request DTO — canonical fields**                                 |
|---------------------------|--------------------------------------------------------------------|
| CreateReportingPeriod     | period_type, start_date, end_date, notes?                          |
| PrepareReview             | expected_version; optional as_of override only when policy permits |
| LockPeriod                | expected_version, approval_note?                                   |
| Reopen                    | expected_version, reason                                           |
| CreateRevision            | source_period_id/implicit path id, reason                          |
| ResolveIssue              | expected issue status/version, resolution_note                     |
| WaiveIssue                | reason (required), expected version                                |
| CreateExportRun           | reporting_period_id, profile_id                                    |
| Validate/Generate/Deliver | expected run/version; deliver note/reference as applicable         |
| AnnualPack                | year, include_sections?, reporting period references?              |

# 11. Read models и response shape policy

Detail endpoints могат да връщат application read models, а не 1:1 таблица. Read model агрегира нужната за един екран информация, без да позволява nested mutation.

| **Endpoint**                           | **Read model minimum**                                                                                                                                                                            |
|----------------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| /trainer-assignments/{id}              | Assignment core, trainer ref, course ref, current contract, current insurance/tax declarations, acceptance, current calculation, payout, compliance summary, allowed_actions, lock_version.       |
| /enrollments/{id}                      | Enrollment core, participant/payer refs, price snapshot, plan/installments, allocations summary, refunds/cancellation, sales docs, derived balance/payment status, allowed_actions, lock_version. |
| /company/dashboard                     | KPI blocks with explicit as_of/currency/source cutoff; drill-down references only.                                                                                                                |
| /reporting-periods/{id}/control-totals | Section + currency totals from locked/review snapshot; source_count and checksum where available.                                                                                                 |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>Allowed actions</strong></p>
<p>UI не трябва да пресъздава domain state machine чрез предположения. Workspace read models трябва да връщат allowed_actions[] или equivalent capability flags, изчислени server-side от текущ state + permissions + prerequisites.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 12. Pagination, filtering, sorting и search

| **Rule**         | **Contract**                                                                                                           |
|------------------|------------------------------------------------------------------------------------------------------------------------|
| Default          | page=1, page_size=50                                                                                                   |
| Max              | page_size=200                                                                                                          |
| Sorting          | sort=field или sort=-field; allowlisted indexed fields only                                                            |
| Filters          | Explicit documented query params; unknown filter → 422                                                                 |
| Search           | q само върху allowlisted текстови полета; не generic DB search                                                         |
| Total            | List response има total и has_next, освен изрично cursor endpoint                                                      |
| Sensitive search | Няма search по decrypted personal_id/IBAN; lookup използва server-side fingerprint-specific workflow при необходимост. |

| **Resource**          | **Allowlisted filters v0.1**                                                     |
|-----------------------|----------------------------------------------------------------------------------|
| trainers              | status, q(code/name/email), sort(created_at/code/last_name)                      |
| trainer-assignments   | status, course_id, trainer_id, service date range                                |
| participants          | status, q(name/email/phone when permitted)                                       |
| enrollments           | status, course_id, participant_id, payment_status derived filter where supported |
| bank-transactions     | direction, reconciliation_status, booking_date range, amount/currency            |
| compliance            | type, status, period range                                                       |
| reporting-periods     | period_type, status, year/date range                                             |
| reconciliation-issues | status, severity, issue_type, period_id                                          |
| audit-events          | resource_type, resource_id, actor_id, action, occurred_at range                  |

# 13. Idempotency, concurrency и transaction contract

| **Сценарий**               | **Contract**                                                                                   |
|----------------------------|------------------------------------------------------------------------------------------------|
| Retry same command         | Same Idempotency-Key + same canonical body → same logical response/resource.                   |
| Key reused, different body | 409 IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST.                                             |
| Stale resource             | If-Match / expected_version mismatch → 409 VERSION_CONFLICT.                                   |
| Command transaction        | State update + child records + audit + outbox/job intent in one DB transaction.                |
| External I/O               | Не се изпълнява докато DB transaction държи long locks; записва се persistent job intent.      |
| Worker mutation            | Worker използва същия application/domain service layer, не директен ad-hoc SQL state mutation. |

# 14. Async commands и BackgroundJob API

| **Operation**                          | **Default mode** | **Result**                                           |
|----------------------------------------|------------------|------------------------------------------------------|
| Contract/document generation           | Async            | 202 JobRef → GeneratedDocument                       |
| Bank statement parsing/import          | Async            | 202 JobRef → BankImportBatch                         |
| Accounting export generation           | Async            | 202 JobRef → GeneratedDocument/export run status     |
| Annual pack                            | Async            | 202 JobRef → GeneratedDocument/ZIP                   |
| Small deterministic domain calculation | Sync             | 201/200; no worker unless performance later requires |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>HTTP/1.1 202 Accepted<br />
{<br />
"job_id": "0e4d...",<br />
"status": "QUEUED",<br />
"result_type": null,<br />
"result_id": null<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 15. Files, uploads и downloads

| **Rule**          | **Requirement**                                                                              |
|-------------------|----------------------------------------------------------------------------------------------|
| Upload            | multipart/form-data; server validates extension/MIME/size and computes SHA-256.              |
| Storage key       | Opaque server-generated; client filename is display metadata only.                           |
| Download          | Authorization checked on source/resource scope before streaming file.                        |
| Generated docs    | Created via Document service/template version; API returns DocumentRef, not filesystem path. |
| Sensitive exports | Download endpoint may require stronger permission; no public presigned URL without policy.   |
| Deletion          | Financial/generated history is not physically deleted through generic file endpoint.         |

# 16. Stable error code catalog — baseline

| **Code**                                      | **HTTP** | **Meaning**                                     |
|-----------------------------------------------|----------|-------------------------------------------------|
| AUTH_REQUIRED                                 | 401      | No valid session                                |
| PERMISSION_DENIED                             | 403      | Permission missing                              |
| RESOURCE_NOT_FOUND                            | 404      | Missing/out-of-scope resource                   |
| VERSION_CONFLICT                              | 409      | Stale optimistic version                        |
| INVALID_STATE                                 | 409      | Command not allowed from current state          |
| IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST | 409      | Key/body mismatch                               |
| VALIDATION_ERROR                              | 422      | Field validation                                |
| TRAINER_DUPLICATE                             | 409      | Duplicate trainer fingerprint                   |
| INVALID_IBAN                                  | 422      | IBAN invalid                                    |
| DUPLICATE_ACTIVE_ASSIGNMENT                   | 409      | Duplicate logical trainer assignment            |
| CONTRACT_INPUT_INCOMPLETE                     | 422      | Missing contract prerequisites                  |
| CONTRACT_VERSION_CONFLICT                     | 409      | Contract version conflict                       |
| MONTH_COVERAGE_INVALID                        | 422      | Insurance months do not cover service period    |
| TAX_INSTRUCTION_INVALID                       | 422      | Tax instruction inconsistent/incomplete         |
| MISSING_LEGAL_INPUT                           | 422      | Calculation missing legal/input facts           |
| INPUTS_CHANGED_RECALCULATE                    | 409      | Approved input snapshot changed before approval |
| PAYOUT_BLOCKED                                | 422      | Payout prerequisites missing                    |
| AMOUNT_OR_CURRENCY_MISMATCH                   | 409      | Bank tx mismatch                                |
| COMPLIANCE_INCOMPLETE                         | 409      | Reporting close blocked                         |
| BANK_IMPORT_DUPLICATE                         | 409      | Same statement/checksum already imported        |
| ALLOCATION_EXCEEDS_AVAILABLE_AMOUNT           | 422      | Allocation exceeds tx available amount          |
| ALLOCATION_INVALID_DIRECTION                  | 422      | Wrong transaction direction                     |
| ENROLLMENT_OUTSTANDING                        | 409      | Close blocked by balance/open case              |
| REFUND_RECONCILIATION_MISMATCH                | 409      | Outgoing transaction mismatch                   |
| REPORTING_PERIOD_BLOCKED                      | 409      | Blocking issues prevent lock                    |
| EXPORT_SOURCE_CHANGED                         | 409      | Source drift after cutoff                       |
| EXPORT_VALIDATION_FAILED                      | 422      | Profile/source validation failure               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>Message text is not a contract</strong></p>
<p>Clients branch on error.code, not on translated message text. details/field_errors are diagnostic payloads; secrets and decrypted personal identifiers never appear there.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 17. OpenAPI organization и generated TypeScript client

| **Tag**             | **Router prefix / examples**                            |
|---------------------|---------------------------------------------------------|
| auth                | /auth                                                   |
| users               | /users, /roles, /permissions                            |
| courses             | /courses                                                |
| trainers            | /trainers                                               |
| trainer-assignments | /trainer-assignments                                    |
| contracts           | /contracts                                              |
| trainer-finance     | /calculations, /payouts                                 |
| compliance          | /compliance                                             |
| participants        | /participants, /payers                                  |
| enrollments         | /enrollments                                            |
| banking             | /bank-imports, /bank-transactions, /payment-allocations |
| reporting           | /company, /reporting-periods, /reconciliation-issues    |
| exports             | /accounting-export-\* , /annual-packs                   |
| files-jobs-audit    | /files, /jobs, /audit-events                            |

| **operationId convention**     | **Пример**                                                                     |
|--------------------------------|--------------------------------------------------------------------------------|
| verbResource / commandResource | listTrainers, createTrainer, getTrainer, updateTrainer                         |
| domain command                 | activateTrainerAssignment, approveFeeCalculation, reconcileTrainerPayout       |
| async command                  | generateTrainerContractDocument, importBankStatement, generateAccountingExport |

- OpenAPI се генерира от drf-spectacular и се валидира в CI.

- TypeScript client се генерира от OpenAPI; frontend не пише ръчно duplicate DTO types за server contracts.

- Всеки enum client-side има unknown fallback, защото добавяне на enum value може да е forward-compatible server change.

- Input/output serializers са отделни от Django models.

# 18. Representative API examples

## 18.1 Create trainer assignment

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/trainer-assignments<br />
Idempotency-Key: 53c2...<br />
Content-Type: application/json<br />
<br />
{<br />
"trainer_id": "7d8d...",<br />
"course_id": "118a...",<br />
"assignment_label": "Основен обучител",<br />
"service_start_date": "2026-10-01",<br />
"service_end_date": "2027-01-31"<br />
}</th>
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
<th>HTTP/1.1 201 Created<br />
{<br />
"id": "c0b1...",<br />
"code": "TAS-2026-0012",<br />
"status": "DRAFT",<br />
"lock_version": 1,<br />
"allowed_actions": ["CREATE_CONTRACT"]<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 18.2 Approve calculation with concurrency

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/calculations/91b4.../approve<br />
Idempotency-Key: 2c1a...<br />
<br />
{<br />
"expected_assignment_version": 8,<br />
"expected_calculation_version": 1,<br />
"approval_note": "Проверено"<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 18.3 Allocate bank transaction

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/bank-transactions/4f33.../allocations<br />
Idempotency-Key: d8ab...<br />
<br />
{<br />
"enrollment_id": "81a2...",<br />
"installment_id": "93dd...",<br />
"amount": "300.00"<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## 18.4 Export generation as async job

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/accounting-export-runs/a5dc.../generate<br />
Idempotency-Key: 0f16...<br />
<br />
{"expected_version": 3}<br />
<br />
→ 202 {"job_id":"...","status":"QUEUED"}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# 19. Security и privacy exposure rules at API boundary

| **Data**               | **API exposure rule**                                                                                                                                            |
|------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Personal ID / ЕГН      | Write accepted only over protected endpoint; read responses expose masked value only unless a narrowly-scoped privileged workflow explicitly requires otherwise. |
| IBAN                   | Read responses expose masked/last4; full value only in specific authorized payout/payment command when business need exists.                                     |
| Password/session token | Никога в response, logs, audit before/after или error details.                                                                                                   |
| Bank counterparty IBAN | Masked by default.                                                                                                                                               |
| Audit before/after     | Allowlist only; encrypted/high-sensitive fields excluded.                                                                                                        |
| Exports/files          | Authorization on every download; no storage paths returned.                                                                                                      |

# 20. Django/DRF implementation structure

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>backend/<br />
davinciflow/ # project package: settings, urls.py (mounts /api/v1), wsgi/asgi<br />
&lt;app&gt;/ # one Django app per domain module (core, courses, trainers, ...; see ADR-0001)<br />
models/ # Django models, constraints<br />
api/ # DRF views/viewsets (thin), serializers (DTOs), urls<br />
services/ # commands / transaction boundary (transaction.atomic)<br />
selectors/ # read queries / read models<br />
domain/ # invariants / calculations / state machines (pure Python)<br />
tests/<br />
shared/ # auth, permissions, error handler, idempotency, audit hooks, jobs, observability</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Rule**          | **Implementation requirement**                                                       |
|-------------------|--------------------------------------------------------------------------------------|
| Thin views        | View/viewset handles auth, permissions, serializer validation and delegates; no domain calculation in the view. |
| Command service   | authorization → load (`select_for_update`) → validate → mutate → audit/outbox → commit (`transaction.atomic`). |
| Query handler     | Read model DTO; no hidden mutations.                                                 |
| Selectors / ORM   | Django ORM used directly in selectors/services; no generic repository layer; no business state transitions in managers/querysets. |
| Exception mapping | Domain/application exceptions → stable error.code via one shared DRF exception handler.             |
| OpenAPI           | `@extend_schema` declares explicit response serializers, status codes and tags; undocumented responses fail review. |

# 21. API test contract

| **Area**       | **Minimum automated coverage**                                                 |
|----------------|--------------------------------------------------------------------------------|
| Contract tests | Every documented route exists with method/path/status/response model.          |
| Auth           | Login/logout/disabled/expired; session cookie config.                          |
| RBAC           | Allow/deny matrix for ADMIN/ACCOUNTANT and specific permissions.               |
| Scope          | Cross-company resource cannot be enumerated/read/mutated.                      |
| Validation     | Malformed JSON, invalid money/date/enum, unknown filters.                      |
| State commands | Happy path + every blocking precondition from 03/04/05.                        |
| Idempotency    | same key/same body; mismatch; concurrent duplicate.                            |
| Concurrency    | stale expected_version/If-Match → 409; no lost update.                         |
| Async          | 202→job→success/failure/retry; handler idempotency.                            |
| Files          | MIME/size, unauthorized download, checksum.                                    |
| OpenAPI        | Schema generation succeeds; generated TypeScript client compiles.              |
| Privacy        | No decrypted personal_id/IBAN/password/token in logs, errors or audit payload. |

# 22. Canonical decisions и delta спрямо 03–07

| **Decision**               | **08 resolution**                                                                                                       |
|----------------------------|-------------------------------------------------------------------------------------------------------------------------|
| Assignment alias paths     | Канонично е /trainer-assignments/{id}/...; /assignments/... alias-и от ранни command tables не се имплементират.        |
| Domain model serialization | Забранено; API DTO слой е задължителен.                                                                                 |
| Status mutation            | PATCH status е забранен; transitions са command endpoints.                                                              |
| Money JSON                 | Decimal string + currency; това важи и ако DB column е numeric.                                                         |
| Full PII reads             | Не се предоставят в generic detail/list DTOs; masked presentation only.                                                 |
| Course workflow            | Решено 2026-10-09: command endpoints /courses/{id}/open, /start, /complete, /cancel, /archive (виж Course status note). |
| Process C exports          | Generate е async 202 по подразбиране; run state остава persistent и auditable.                                          |
| Bank import                | Async job + immutable batch/transactions; duplicate protection едновременно на command и transaction fingerprint ниво.  |

# 23. Препоръчителен ред за API имплементация

| **Slice** | **API scope**                                                        |
|-----------|----------------------------------------------------------------------|
| 1         | Auth/me + shared errors/request_id + permissions skeleton.           |
| 2         | Courses CRUD + trainers CRUD + audit.                                |
| 3         | TrainerAssignment create/read + contract create/sign.                |
| 4         | Insurance/tax declarations + activate/complete/accept.               |
| 5         | Calculation + payout + bank transaction read/reconcile.              |
| 6         | Compliance batch commands.                                           |
| 7         | Participants/payers/enrollment + price/plan/activate.                |
| 8         | Bank import + allocation/reversal + refunds/cancellation.            |
| 9         | Company dashboard + reporting periods + reconciliation.              |
| 10        | Accounting exports + annual packs + file/job flows.                  |
| 11        | OpenAPI generated TS client locked in CI + full RBAC/contract suite. |

# 24. Definition of Done за 08

| **ID**     | **Критерий**                                                                                                          |
|------------|-----------------------------------------------------------------------------------------------------------------------|
| API-DOD-01 | Всички public internal routes са под /api/v1 и имат stable operationId.                                               |
| API-DOD-02 | Process A/B/C endpoint catalogs са канонични и без alias duplication.                                                 |
| API-DOD-03 | Input/output serializers не са директно Django models (`fields = '__all__'` е забранено) и не разкриват encrypted/high-sensitive persistence fields.                 |
| API-DOD-04 | Всеки mutating command има permission, idempotency policy, concurrency policy, transaction boundary и audit behavior. |
| API-DOD-05 | Error envelope/error codes са централизирани и contract-tested.                                                       |
| API-DOD-06 | Lists следват еднакъв pagination/filter/sort contract.                                                                |
| API-DOD-07 | Async operations използват persistent BackgroundJob contract и 202 semantics.                                         |
| API-DOD-08 | OpenAPI schema генерира compile-able TypeScript client.                                                               |
| API-DOD-09 | Security tests доказват scope/RBAC/privacy rules.                                                                     |
| API-DOD-10 | Документът е достатъчен за имплементация на DRF views/serializers без нов transport design decisions.               |

# 25. Следващ технически документ

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><p><strong>09 — SECURITY &amp; PRIVACY v0.1</strong></p>
<p>След 08 следва да се фиксират VPN/application trust boundaries, session/auth adapter, RBAC enforcement, encryption/key management, secrets, PII classification, logging/audit redaction, firewall/SSH, threat model и security test gates. След това 10 — Documents &amp; Templates и 11 — Legal Rules &amp; Calculation Engine.</p></th>
</tr>
</thead>
<tbody>
</tbody>
</table>
