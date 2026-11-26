**09 — SECURITY & PRIVACY**

**Сигурност, защита на лични данни и operational controls**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                              |
|----------------------|-----------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                       |
| Статус               | Baseline за security/privacy implementation                                                               |
| Дата                 | 23.09.2026                                                                                                |
| Родителски документи | 01 Architecture; 02 Domain; 06 Shared Contracts; 07 DB; 08 API                                            |
| Среда                | Private web application, WireGuard VPN, Docker, own Linux server                                          |
| Чувствителни данни   | ЕГН/ЛНЧ, IBAN, адреси, договори, данъчни/осигурителни и финансови данни                                   |
| Основна цел          | Defense-in-depth: VPN + HTTPS + application auth + RBAC + encryption + audit + backup + secure operations |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Security baseline<br />
</strong>Приложението се счита за система с чувствителни лични и финансови данни. Достъпът е private-by-default; нито PostgreSQL, нито API, нито административният UI са публично достъпни извън VPN.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, обхват и security principles**

Този документ определя задължителните security и privacy controls за приложението, сървъра, API, базата, документите, backup-ите и operational процесите. Той е техническа спецификация за имплементация, не замества правен анализ на конкретни срокове за съхранение или организационни задължения.

## **1.1 Основни принципи**

| **ID** | **Принцип**                 | **Изискване**                                                               |
|--------|-----------------------------|-----------------------------------------------------------------------------|
| SEC-01 | Private by default          | Приложението не е публично достъпно; network access е през WireGuard VPN.   |
| SEC-02 | Least privilege             | Всеки user/service получава само необходимите permissions.                  |
| SEC-03 | Defense in depth            | VPN не замества HTTPS, login, RBAC, DB controls или encryption.             |
| SEC-04 | Deny by default             | Липсващ permission или scope води до отказ.                                 |
| SEC-05 | Data minimization           | Събират се само данни, нужни за процесите A/B/C.                            |
| SEC-06 | No secrets in code          | Secrets не се commit-ват в Git и не се включват в images.                   |
| SEC-07 | Auditability                | Критичните действия са проследими по actor, time, resource и request_id.    |
| SEC-08 | Immutable financial history | Одобрени калкулации/плащания не се редактират без revision/correction flow. |
| SEC-09 | Recoverability              | Backup се счита за валиден само ако restore е тестван.                      |
| SEC-10 | Safe failure                | Грешките не разкриват stack trace, credentials или PII.                     |

# **2. Threat model и trust boundaries**

<img src="assets/09/media/image1.png" style="width:6.65in;height:1.176in" />

Основните заплахи за v1 са компрометиран служебен акаунт/устройство, откраднат VPN ключ, неправилно authorization правило, SQL/API vulnerability, изтичане през logs/backups/files, malware на host-а, човешка грешка и загуба/повреда на данни.

| **Заплаха**                | **Контроли**                                                                                       |
|----------------------------|----------------------------------------------------------------------------------------------------|
| Откраднат VPN peer         | Individual peer keys, revoke procedure, firewall, app login, short session lifetime.               |
| Компрометиран user         | RBAC, least privilege, session revocation, audit, optional MFA.                                    |
| Broken authorization       | Central permission checks, company scope, integration tests за 403/404.                            |
| Injection                  | ORM/parameterized queries, validation, no string-built SQL from user input.                        |
| Data exfiltration via logs | PII redaction, structured logs, no body logging by default.                                        |
| Malicious/unsafe upload    | Allowlist types, size limits, MIME/content checks, randomized storage keys, no executable serving. |
| Ransomware/server loss     | Off-site encrypted backup, immutable/versioned copy where possible, restore drills.                |
| Accidental overwrite       | Optimistic concurrency, audit, append-only financial events, DB constraints.                       |

# **3. Network security, VPN и firewall**

## **3.1 External exposure**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>PUBLIC INTERNET<br />
ALLOW: WireGuard UDP &lt;configured_port&gt;<br />
DENY: 22/SSH, 80/443 app, 5432/PostgreSQL, Django/gunicorn/Next.js internal ports<br />
<br />
VPN NETWORK<br />
ALLOW: HTTPS to application<br />
ALLOW: SSH to server only for authorized admin peers<br />
DENY: direct PostgreSQL access for ordinary users</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **3.2 WireGuard peer policy**

| **Правило**           | **Изискване**                                                            |
|-----------------------|--------------------------------------------------------------------------|
| One device = one peer | Не се споделят private keys между устройства/хора.                       |
| Peer naming           | manager-laptop, accountant-laptop, admin-maintenance и т.н.              |
| Revocation            | Загубено/сменено устройство се премахва незабавно от server config.      |
| AllowedIPs            | Минималният необходим private subnet; не се маршрутизира излишен трафик. |
| Private key storage   | Само на endpoint device; не се пази в project repo или application DB.   |
| Admin SSH             | Само през VPN и SSH public keys; password SSH се забранява.              |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не приемаме VPN за identity<br />
</strong>VPN удостоверява peer/device на мрежово ниво. Всеки application user продължава да се логва отделно и authorization се прави от backend-а.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **4. Identity, authentication и sessions**

v1 има само вътрешни потребители. Няма self-registration, public password reset или профили за курсисти/обучители.

| **Control**      | **Baseline**                                                                                                    |
|------------------|-----------------------------------------------------------------------------------------------------------------|
| User creation    | Само ADMIN/SUPERADMIN workflow; bootstrap admin се създава чрез controlled provisioning.                        |
| Passwords        | Ако се използват локални пароли: Argon2id/bcrypt чрез доказана библиотека; никога plaintext/reversible storage. |
| MFA              | Препоръчително за ADMIN/ACCOUNTANT; архитектурата трябва да допуска OIDC/MFA provider без domain промени.       |
| Sessions         | Server-managed session; Secure, HttpOnly cookie; SameSite Lax/Strict; absolute + idle expiration.               |
| Session rotation | Нова session идентичност след successful login/privilege-sensitive reauthentication.                            |
| Logout           | Server-side invalidation.                                                                                       |
| Disabled user    | Всички активни sessions стават невалидни.                                                                       |
| Failed login     | Rate limit + security event; без user enumeration в error message.                                              |

## **4.1 Suggested v1 session policy**

| **Параметър**            | **Baseline**                                                           |
|--------------------------|------------------------------------------------------------------------|
| Idle timeout             | 30–60 минути за административна сесия.                                 |
| Absolute lifetime        | 8–12 часа; конфигурируемо.                                             |
| Remember me              | Изключено във v1.                                                      |
| Concurrent sessions      | Позволени само ако са audit-нати; ADMIN може да revoke-ва.             |
| Sensitive action re-auth | Опционално за user administration, key rotation или критични settings. |

# **5. Authorization, RBAC и company scope**

Backend е единственият authoritative enforcement point. UI може да скрива бутони, но това никога не е security control.

| **Контрол**                | **Implementation rule**                                                             |
|----------------------------|-------------------------------------------------------------------------------------|
| Permissions                | Endpoint/command проверява permission code, не role name.                           |
| Company scope              | Всеки business resource се валидира спрямо company scope от session.                |
| Object-level authorization | ID в URL никога не е достатъчен; resource ownership/scope се проверява server-side. |
| 404 vs 403                 | За ресурси извън scope може да се върне 404, за да не се разкрива съществуване.     |
| Privileged changes         | Role/permission/user activation changes се audit-ват.                               |
| Background jobs            | Job изпълнява същите domain invariants; service actor се записва в audit.           |

# **6. Data classification и privacy handling**

<img src="assets/09/media/image2.png" style="width:4.6in;height:7.64378in" />

## **6.1 Classification**

| **Клас**     | **Примери**                                    | **Контрол**                                                                             |
|--------------|------------------------------------------------|-----------------------------------------------------------------------------------------|
| PUBLIC       | Няма такива business данни във v1              | Може да се публикува само след изрично решение.                                         |
| INTERNAL     | Course names, internal statuses                | VPN + login; normal application access.                                                 |
| CONFIDENTIAL | Contracts, calculations, payments, tax records | RBAC, audit, encrypted backup, restricted export.                                       |
| RESTRICTED   | ЕГН/ЛНЧ, IBAN, credentials, secret keys        | Field protection/encryption where appropriate, strict masking, no logs, minimal access. |

## **6.2 Data minimization**

- Не събираме присъствия, учебни материали, задачи или LMS данни.

- Курсист няма application account; обучител няма application account във v1.

- Личен идентификатор се пази само ако е необходим за договорен/данъчно-осигурителен процес.

- UI показва masked стойности при списъци; пълната стойност се показва само в контекст, който я изисква.

- Export-ите включват само полетата, нужни за конкретния счетоводен/административен purpose.

## **6.3 Masking examples**

| **Поле** | **List view**                       | **Detail/authorized view**                |
|----------|-------------------------------------|-------------------------------------------|
| ЕГН/ЛНЧ  | \*\*\*\*\*\*\*\*\*\* или \*\*\*6789 | Пълна стойност само при permission.       |
| IBAN     | BG\*\* \*\*\*\* \*\*\*\* 1234       | Пълна стойност за payment/admin контекст. |
| Email    | По избор частично masked            | Пълно за операционна употреба.            |
| Address  | Не се показва в списък              | Detail/contract generation само.          |

# **7. Encryption и key management**

## **7.1 In transit**

- WireGuard за network tunnel.

- HTTPS/TLS между browser и Caddy дори вътре във VPN.

- Вътрешните Docker услуги не се публикуват към host без необходимост.

- External backup transport използва encrypted channel.

## **7.2 At rest**

| **Data**          | **Baseline**                                                                                                                    |
|-------------------|---------------------------------------------------------------------------------------------------------------------------------|
| PostgreSQL volume | Host/disk encryption е препоръчителна; restricted fields могат да имат application-level encryption според operational нуждата. |
| Documents         | Private filesystem/object storage; без public URLs; server-authorized download.                                                 |
| Backups           | Encrypted before/off-site storage; encryption key не се пази само до backup-а.                                                  |
| Secrets           | Docker secrets/env from protected deployment store; не в Git, DOCX спецификации или DB rows.                                    |

## **7.3 Key rotation**

Ключовете за backup/encryption/signing трябва да имат documented owner, rotation procedure и recovery procedure. Ротация не трябва да прави старите архиви невъзстановими без планирана re-encryption стратегия.

# **8. Secrets management**

| **Secret**                     | **Къде се пази**                                                        | **Забранено**                                   |
|--------------------------------|-------------------------------------------------------------------------|-------------------------------------------------|
| DATABASE_URL/password          | Production secret store / protected env file with root-only permissions | Git, Dockerfile, frontend bundle                |
| Session signing/encryption key | Secret store / host-protected config                                    | Source code, logs                               |
| Backup encryption key          | Отделно от backup storage; controlled admin access                      | Само на същия server                            |
| WireGuard private keys         | Само endpoint/server protected files                                    | Application DB, Git                             |
| SMTP/API credentials           | Secret store                                                            | Database plaintext unless specifically designed |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Secret scanning<br />
</strong>CI трябва да включва secret scanning и да блокира известни credentials/keys преди merge. При accidental commit секретът се счита компрометиран и се rotate-ва; изтриването от Git history не е достатъчно.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. API и web security controls**

| **Област**       | **Изискване**                                                                                                        |
|------------------|----------------------------------------------------------------------------------------------------------------------|
| Input validation | DRF serializers + domain validation; allowlist за enums/filters/sorts.                                              |
| SQL              | Django ORM/parameterized SQL; забранен е string interpolation с user input (вкл. raw SQL и `extra()`).                                          |
| CSRF             | Ако auth е cookie-based, state-changing requests използват SameSite + CSRF strategy според framework implementation. |
| CORS             | Не се използва wildcard; при same-origin deployment CORS се държи минимален/изключен.                                |
| Security headers | CSP, X-Content-Type-Options, Referrer-Policy, frame-ancestors/anti-clickjacking, HSTS когато HTTPS setup е стабилен. |
| Rate limiting    | Login и други abuse-prone endpoints; не се използва за бизнес authorization.                                         |
| Request limits   | Body/file size limits на Caddy и API.                                                                                |
| Errors           | Без stack traces, SQL errors, filesystem paths, secrets или full PII.                                                |
| OpenAPI docs     | В production достъпът е restricted/disabled за неоторизирани users.                                                  |
| Django admin     | Не е инсталиран/рутиран в production; не се използва за бизнес мутации (заобикаля commands, audit и idempotency). |

# **10. File and document security**

Документите съдържат договорни и лични данни и се третират като confidential/restricted resources, а не като статични публични файлове.

| **Control**      | **Rule**                                                                                                  |
|------------------|-----------------------------------------------------------------------------------------------------------|
| Storage key      | Random/opaque key; original filename не определя filesystem path.                                         |
| Path traversal   | Никога не се конкатенира raw filename към server path.                                                    |
| Upload allowlist | Само позволени MIME/types; size limit; content sniffing при необходимост.                                 |
| Download         | Authenticated, authorized endpoint или short-lived signed internal URL.                                   |
| Integrity        | SHA-256/file hash + size + created_at + source entity.                                                    |
| Templates        | Versioned и admin-controlled; template upload не изпълнява macros/scripts.                                |
| Office macros    | Macro-enabled formats не се допускат във v1, освен ако няма отделно security решение.                     |
| Deletion         | Business/legal retention rule; physical deletion се audit-ва и не засяга immutable references без policy. |

# **11. Database security**

| **Control**     | **Implementation**                                                                       |
|-----------------|------------------------------------------------------------------------------------------|
| Network         | PostgreSQL port не е публикуван публично/VPN users.                                      |
| DB users        | Отделен application user с минимални privileges; migration role може да е отделна.       |
| Ownership       | Schema/table ownership не се дава на runtime app user, ако deployment моделът позволява. |
| Constraints     | FK/UNIQUE/CHECK/NOT NULL се използват като последна линия за integrity.                  |
| Backups         | DB dumps/WAL съдържат PII и се третират като RESTRICTED.                                 |
| Admin access    | psql административен достъп само през SSH/VPN и само за оторизирани лица.                |
| Production data | Не се копира в development/staging без anonymization или изрична контролирана процедура. |

# **12. Logging, audit и privacy**

## **12.1 Application logs**

Logs са operational diagnostics, не business audit. Те трябва да са полезни без да съдържат sensitive payloads.

| **Може да се логва**                                               | **Не трябва да се логва**                         |
|--------------------------------------------------------------------|---------------------------------------------------|
| request_id, route template, status, latency, actor user_id, job_id | Passwords, session cookies/tokens, WireGuard keys |
| resource UUID/code, event type                                     | Пълно ЕГН/ЛНЧ, пълен IBAN по подразбиране         |
| error code и sanitized exception category                          | Request/response body на чувствителни endpoints   |
| IP/VPN source при security purpose и retention policy              | Generated contract/document content               |

## **12.2 Audit trail**

- AuditEvent е append-only и има actor, action, resource_type/id, request_id, occurred_at.

- Критични събития: login/logout, denied access, user/role changes, contract generation/approval, calculations, payouts, compliance exports, refunds, reporting period close/reopen, document deletion.

- Audit metadata не трябва да дублира пълни sensitive documents или plaintext secrets.

- Корекцията на бизнес факт създава нов event/revision; не редактира audit history.

# **13. Backup, restore и disaster recovery security**

| **Control**  | **Baseline**                                                                                         |
|--------------|------------------------------------------------------------------------------------------------------|
| Daily        | Encrypted DB + documents backup; 30-day baseline retention.                                          |
| Weekly       | 6-month baseline retention.                                                                          |
| Monthly      | Long-term retention според фирмена/legal policy.                                                     |
| Off-site     | Поне едно копие извън основния server/storage failure domain.                                        |
| Access       | Backup credentials са отделни и ограничени.                                                          |
| Restore test | Периодичен автоматизиран/документиран restore в изолирана среда.                                     |
| RPO/RTO      | Да се фиксират в 17 Backup/DR; v1 целта е възстановимост преди сложна high-availability архитектура. |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Backup е чувствителен dataset<br />
</strong>Backup съдържа всички ограничения на production данните. Той не може да се качва в лични cloud акаунти или незащитени NAS/USB устройства.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **14. Privacy lifecycle: collection, retention, deletion**

Софтуерът трябва да може да изпълнява retention policy, но конкретните срокове се конфигурират/валидирани отделно спрямо приложимите счетоводни, данъчни и правни изисквания.

| **Етап**      | **Software requirement**                                                                             |
|---------------|------------------------------------------------------------------------------------------------------|
| Collection    | Полето има описан business purpose; не се събира „за всеки случай“.                                  |
| Use           | Достъпът следва permission и purpose.                                                                |
| Export        | Export profile включва само необходимите колони.                                                     |
| Retention     | Record/document type има retention category/config; системата може да маркира eligible_for_deletion. |
| Deletion      | Контролирана операция с permission, audit и dependency check.                                        |
| Anonymization | При нужда за тест/аналитика се използва irreversible anonymization, не просто masking UI.            |

## **14.1 Data subject / correction support**

- Системата трябва да позволява корекция на неточни master данни с audit trail.

- Финансови/официални snapshots не се променят мълчаливо; използва се revision/correction mechanism.

- При export на лични данни се използва controlled admin function, не ad-hoc DB dump.

- Право на изтриване/ограничаване не се автоматизира без dependency/retention rules, защото някои записи могат да имат задължително съхранение.

# **15. Docker, host и runtime hardening**

| **Област**       | **Baseline**                                                                                |
|------------------|---------------------------------------------------------------------------------------------|
| Containers       | Non-root user където е възможно; read-only filesystem за services, които не пишат.          |
| Images           | Pinned versions/digests за production; vulnerability scanning в CI.                         |
| Privileges       | Без --privileged; минимални Linux capabilities.                                             |
| Volumes          | Само нужните volumes; DB/document storage не се mount-ва в web контейнера.                  |
| Environment      | STAGING и PRODUCTION имат отделни DB, secrets и document storage.                           |
| Host             | Security updates, firewall, SSH keys, fail2ban/appropriate monitoring, minimal packages.    |
| Docker socket    | Не се mount-ва в application containers.                                                    |
| Outbound network | Worker/API имат само необходимия outbound access; по-късно може да се enforce-ва allowlist. |

# **16. Security testing и secure SDLC**

## **16.1 Mandatory automated checks**

| **Check**                            | **Къде**            | **Gate**                                        |
|--------------------------------------|---------------------|-------------------------------------------------|
| Unit/integration authorization tests | CI                  | Merge blocked on failure                        |
| Dependency vulnerability scan        | CI                  | High/Critical require review/fix                |
| Secret scanning                      | Pre-commit/CI       | Merge blocked                                   |
| Static analysis/lint                 | CI                  | Merge blocked for configured severity           |
| Container image scan                 | Build pipeline      | Production deploy blocked for critical findings |
| Migration test                       | CI ephemeral DB     | Upgrade path must pass                          |
| Security headers/API smoke           | Staging             | Release gate                                    |
| Backup restore drill                 | Operations schedule | Documented pass/fail                            |

## **16.2 Required security tests**

- Unauthenticated request → 401.

- Authenticated without permission → 403/404 according to contract.

- Cross-company resource access → denied.

- IDOR tests за trainer/enrollment/document/payment/export resources.

- Duplicate idempotency key with different body → 409.

- Stale version update → 409.

- File path traversal and disallowed MIME/type → rejected.

- Logs do not contain known seeded EGN/IBAN/password test values.

- Disabled user session becomes unusable.

- Backup can be restored into isolated environment.

# **17. Incident response baseline**

1\. Detect: alert/report identifies suspicious event or data exposure.

2\. Contain: disable user/session, revoke VPN peer, rotate affected credentials, isolate service if needed.

3\. Preserve evidence: retain relevant audit/logs and timestamps; do not destroy history during cleanup.

4\. Assess scope: resources, users, period, data classes and backups affected.

5\. Recover: restore clean service/data if necessary and verify integrity.

6\. Rotate: compromised secrets/keys/passwords are replaced, not merely hidden.

7\. Document: incident timeline, root cause, corrective actions and required notifications are handled according to applicable organizational/legal procedure.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No silent fixes<br />
</strong>Security incident не се „поправя“ чрез изтриване на логове или ръчна промяна на production DB. Всяка corrective action трябва да остави проследим record.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **18. Security configuration matrix**

| **Настройка**  | **LOCAL**      | **STAGING**              | **PRODUCTION**               |
|----------------|----------------|--------------------------|------------------------------|
| VPN required   | Не             | Да                       | Да                           |
| HTTPS          | Dev optional   | Да                       | Да                           |
| Real PII       | Не             | Не/анонимизирано         | Да                           |
| Debug mode     | Да             | Ограничено               | Не                           |
| OpenAPI docs   | Да             | Authenticated            | Authenticated/disabled       |
| Secrets        | Dev-only       | Separate staging secrets | Production secret store      |
| Backups        | Optional       | Recommended              | Mandatory encrypted off-site |
| Audit          | Да             | Да                       | Да                           |
| Security scans | Local optional | CI required              | CI + release gate            |

# **19. Security Definition of Done**

Feature не е завършен, ако работи функционално, но нарушава security contract.

| **DoD item**            | **Pass condition**                                       |
|-------------------------|----------------------------------------------------------|
| Authentication          | Endpoint е защитен според 08 API spec.                   |
| Authorization           | Permission + scope tests има за allow и deny cases.      |
| Sensitive data          | Няма leakage в logs/errors/frontend storage.             |
| Audit                   | Business/security significant action създава AuditEvent. |
| Concurrency/idempotency | При приложим command са имплементирани и тествани.       |
| Validation              | Untrusted input се валидира server-side.                 |
| Files                   | Upload/download следват 10 File Security.                |
| Secrets                 | Няма secret в repo/image/client bundle.                  |
| Tests                   | Security acceptance tests минават в CI.                  |
| Docs                    | Нова security-sensitive dependency/config е описана.     |

# **20. Implementation order**

1\. WireGuard/VPN и host firewall baseline.

2\. Production/staging network separation и Caddy HTTPS.

3\. Authentication/session adapter + user disable/revoke.

4\. Permission framework + company/resource scope enforcement.

5\. Secrets handling и secure configuration loading.

6\. Central logging + request_id + PII redaction.

7\. AuditEvent persistence и security events.

8\. File/document private storage and authorized download.

9\. Backup encryption + off-site target + restore test.

10\. CI security gates: secret/dependency/container scan.

11\. Retention/deletion configuration след legal/accounting validation.

12\. Incident response runbook и periodic access review.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Следващ документ<br />
</strong>10 — Documents &amp; Templates v0.1: versioned DOCX/PDF templates, field mapping, rendering/generation pipeline, storage, hashing, regeneration rules и официални/машинни формати.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>
