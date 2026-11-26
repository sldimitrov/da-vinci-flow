**10 — DOCUMENTS & TEMPLATES**

**Генериране, версиониране, финализиране и съхранение на документи**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                         |
|----------------------|------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                  |
| Статус               | Baseline за implementation                                                                           |
| Дата                 | 23.09.2026                                                                                           |
| Родителски документи | 01 Architecture; 02 Domain; 03/04/05 Processes; 06 Shared Contracts; 07 DB; 08 API; 09 Security      |
| Основен принцип      | Data first, documents second; document = immutable output from versioned data + template/exporter.   |
| MVP engines          | DOCX template renderer → PDF; official exporter adapters; CSV/XLSX report generation                 |
| Извън обхват         | LMS content; public document portal; qualified e-signature platform; OCR/document editing in browser |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Цел<br />
</strong>Всеки документ трябва да може да бъде проследен до конкретен бизнес source, конкретна template/exporter версия, конкретни snapshot inputs и checksum. FINAL документ никога не се презаписва.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, обхват и терминология**

Документният subsystem превръща валидирани domain данни в DOCX, PDF, CSV/XLSX или официален машинен формат. Той не е място за ръчно поддържане на бизнес факти. Source of truth остават domain entities и заключените им snapshots.

| **Термин**        | **Значение**                                                                           |
|-------------------|----------------------------------------------------------------------------------------|
| Template          | Версиониран изходен шаблон за вътрешен документ.                                       |
| Exporter          | Версиониран код/adapter за официален или машинен формат.                               |
| Render context    | Каноничен набор от вече валидирани стойности, подадени към renderer.                   |
| GeneratedDocument | Metadata + file artifact, произведен от template/exporter.                             |
| FINAL             | Финализиран immutable artifact; корекцията създава нова версия.                        |
| Evidence          | Подписано копие, външна референция или друго доказателство за изпълнено действие.      |
| Official form     | Формат/образец, определен от институция; не се „прерисува“ произволно от приложението. |

# **2. Документни категории**

| **Категория**                   | **Примери**                                                                         | **Engine / ownership**                                               |
|---------------------------------|-------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| A. Internal legal/operational   | Граждански договор, декларация за осигурителен статус, приемо-предавателен протокол | Versioned DOCX template; domain-owned data.                          |
| B. Regulated / official         | Сметка за изплатени суми, служебна бележка, compliance payload                      | Official template/exporter version; LegalRuleSet pins applicability. |
| C. Sales documents              | Invoice / credit note / other when required                                         | SalesDocument metadata + document renderer/exporter.                 |
| D. Accounting/reporting exports | CSV/XLSX + manifest, reconciliation report                                          | Exporter profile + reporting snapshot.                               |
| E. Evidence / attachments       | Signed scan, external submission receipt                                            | StoredFile + evidence link; never interpreted as master data.        |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Не се генерира документ без business reason<br />
</strong>Ако информацията е достатъчно представена като structured data и няма правна/оперативна нужда от файл, файл не се създава. Това пази системата от „Word-driven“ администрация.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Архитектура на document subsystem**

<img src="assets/10/media/image1.png" style="width:6.55in;height:0.93655in" />

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>Domain service -&gt; DocumentContextBuilder -&gt; Template/Exporter Registry -&gt; Renderer -&gt; Validation -&gt; StoredFile -&gt; GeneratedDocument -&gt; Finalize<br />
|<br />
+-&gt; BackgroundJob for long-running generation</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

- Backend е единственият owner на render context и finalization rules.

- Frontend изпраща command, не raw template variables.

- Renderer няма право сам да чете произволни таблици; получава explicit typed context.

- Файлът се записва с opaque storage key; download минава през authorization.

# **4. Template lifecycle**

<img src="assets/10/media/image2.png" style="width:5.9in;height:1.38085in" />

| **Статус** | **Редактиране** | **Използване за нов документ** | **Правило**                                              |
|------------|-----------------|--------------------------------|----------------------------------------------------------|
| DRAFT      | Да              | Не                             | Може да се качва нов file content и да се валидира.      |
| ACTIVE     | Не              | Да                             | Immutable; поправка = нов version_no.                    |
| RETIRED    | Не              | Не                             | Остава за historical traceability и regeneration checks. |

## **4.1 Activation gate**

- Уникални company_id + code + version_no.

- Template file checksum е изчислен и съвпада със StoredFile.sha256.

- Template placeholders минават static validation срещу declared context schema.

- Smoke render с fixture data завършва успешно.

- PDF render няма clipping/missing glyphs при QA fixture.

- Няма active validity overlap за същия template code според policy.

# **5. GeneratedDocument lifecycle**

| **Статус** | **Смисъл**                                                          | **Mutable?**     | **Допустим следващ**                   |
|------------|---------------------------------------------------------------------|------------------|----------------------------------------|
| GENERATED  | Файлът е произведен и валидиран, но не е финален business artifact. | Metadata limited | FINAL / VOID                           |
| FINAL      | Официално използван вътрешен artifact.                              | Не               | SUPERSEDED / VOID чрез отделна команда |
| SUPERSEDED | Има по-нова валидна версия.                                         | Не               | —                                      |
| VOID       | Анулиран; запазва се за audit.                                      | Не               | —                                      |

## **5.1 Idempotency**

Generation command е idempotent по company + document_type + source_type + source_id + source_revision + template/exporter version + requested output format. Повторен request със същия Idempotency-Key връща съществуващия job/document, а не създава дубликат.

# **6. Render context и snapshots**

Renderer получава каноничен context object. Той не трябва да извлича „live“ данни по време на rendering. ContextBuilder предварително резолвира текущата договорна версия, party snapshots, calculation version и rule-set references.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>{<br />
"schema": "trainer_contract.v1",<br />
"source": {"assignment_id":"...", "contract_id":"...", "contract_version":2},<br />
"company": {...snapshot...},<br />
"trainer": {...snapshot...},<br />
"course": {...snapshot...},<br />
"terms": {...snapshot...},<br />
"formatting": {"locale":"bg-BG", "currency":"EUR"}<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Rule**            | **Implementation**                                                                            |
|---------------------|-----------------------------------------------------------------------------------------------|
| Canonical JSON      | Sort keys + normalized dates/decimals before hashing.                                         |
| Context hash        | SHA-256 върху canonical render context; пази се към GeneratedDocument.                        |
| PII duplication     | Не пазим пълен render context втори път, ако source entity има достатъчен immutable snapshot. |
| Trace references    | Пазим source IDs + version/revision references, нужни за audit.                               |
| Mutable master data | Име/адрес/IBAN промяна по-късно не изменя вече FINAL документ.                                |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Schema delta за 07 v0.2<br />
</strong>Към generated_documents се препоръчват render_context_sha256 CHAR(64), source_revision_json JSONB (само IDs/versions, без plaintext restricted PII) и supersedes_document_id UUID nullable. Това не променя domain semantics, а усилва reproducibility и traceability.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **7. Storage, file naming и integrity**

| **Поле/аспект**   | **Правило**                                                                                  |
|-------------------|----------------------------------------------------------------------------------------------|
| storage_key       | Server-generated opaque key, напр. company/\<uuid\>/\<uuid\>.pdf; не съдържа ЕГН/име.        |
| original_filename | Само display name, sanitized; никога filesystem path.                                        |
| MIME              | Allowlist; DOCX/PDF/CSV/XLSX/XML според document type.                                       |
| Checksum          | SHA-256 след final byte generation; verification при download/backup restore при нужда.      |
| Permissions       | Private storage; no public static URLs.                                                      |
| Deletion          | Logical deletion/retention workflow; FINAL legal/financial docs не се hard-delete-ват от UI. |
| Encryption        | At-rest според 09; backup също encrypted.                                                    |
| Download          | Authorized API response / short-lived internal stream; audit за sensitive FINAL docs.        |

## **7.1 Human-readable filename**

Display filename може да е човекочетим, но се генерира от safe identifiers, напр. CONTRACT_TAS-2026-0012_v2.pdf. ЕГН, IBAN и пълно име не са задължителни във filename.

# **8. Document catalog — Process B: Обучители**

| **Code**                  | **Trigger**                               | **Source**                                                             | **Output / finalization**                                 |
|---------------------------|-------------------------------------------|------------------------------------------------------------------------|-----------------------------------------------------------|
| TRAINER_CONTRACT          | PrepareContract / SignContract            | TrainerAssignment + TrainerContract + Company/Trainer/Course snapshots | DOCX + PDF; FINAL при SignContract или explicit finalize. |
| INSURANCE_DECLARATION     | Create/confirm declaration                | InsuranceDeclaration + InsuranceMonthStatus                            | DOCX/PDF; вътрешен образец; FINAL при confirm.            |
| TAX_INSTRUCTION_Q4        | Когато applicable                         | TrainerTaxInstruction                                                  | DOCX/PDF; FINAL при confirm; само когато policy изисква.  |
| ACCEPTANCE_PROTOCOL       | FinalizeAcceptance                        | Acceptance + exact contract/assignment snapshots                       | PDF/DOCX; FINAL за ACCEPTED state.                        |
| FEE_CALCULATION_STATEMENT | ApproveCalculation                        | FeeCalculation details_snapshot                                        | PDF optional internal statement; не е source of truth.    |
| PAID_AMOUNTS_STATEMENT    | Eligibility/payment event when applicable | Approved FeeCalculation + payout facts                                 | Official/regulated renderer/exporter version.             |
| TRAINER_ANNUAL_INFO       | Request/annual close                      | Eligible year-to-date paid facts                                       | PDF; informational; request-driven/annual.                |
| TERMINATION_DOCUMENT      | Cancellation before service when required | Contract + cancellation reason                                         | Optional/MVP extension; versioned template.               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Подписан договор<br />
</strong>Generated contract PDF/DOCX и подписаното доказателство не са едно и също. Ако подписването е извън системата, signed scan/file се пази като evidence linked към contract/document; генерираният original остава непроменен.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. Document catalog — Process A: Курсисти и приходи**

| **Code**             | **Кога**                                      | **Source**                                    | **MVP**                                                       |
|----------------------|-----------------------------------------------|-----------------------------------------------|---------------------------------------------------------------|
| REGISTRATION_RECORD  | По избор/при нужда                            | Enrollment snapshot                           | Не се генерира по подразбиране; structured data е достатъчна. |
| SALES_INVOICE        | Когато DocumentRequirementResolver го изисква | SalesDocument + payer snapshot + LegalRuleSet | PDF; FINAL numbered document.                                 |
| SALES_CREDIT_NOTE    | Корекция/refund когато applicable             | SalesDocument + original reference            | PDF; FINAL; linked to original document.                      |
| PAYMENT_CONFIRMATION | По избор                                      | Enrollment + allocations                      | Не е required за MVP; банковите факти са source of truth.     |
| REFUND_CONFIRMATION  | По избор                                      | Refund + bank reconciliation                  | Internal informational PDF only if operationally useful.      |

Системата не създава Word „Заявка за участие“. Регистрацията е structured Enrollment; документ се създава само когато има business/legal requirement.

# **10. Process C, compliance и machine exports**

| **Artifact**          | **Source**                               | **Формат**              | **Правило**                                                                      |
|-----------------------|------------------------------------------|-------------------------|----------------------------------------------------------------------------------|
| ACCOUNTING_EXPORT     | ReportingPeriod + ExportProfile snapshot | CSV/XLSX/other          | GeneratedDocument + manifest/checksum; immutable per run.                        |
| RECONCILIATION_REPORT | ReportingPeriod + issues                 | PDF/XLSX optional       | Human review artifact; data stays in DB.                                         |
| COMPLIANCE_PAYLOAD    | ComplianceBatch + items                  | XML/CSV/official format | Exporter adapter pinned to schema/version; not arbitrary DOCX.                   |
| SUBMISSION_RECEIPT    | External submission result               | PDF/XML/other upload    | Evidence file with external reference and captured timestamp.                    |
| ANNUAL_PACK           | Annual closed facts                      | ZIP/PDF/XLSX manifest   | Optional background job; package contains references, not duplicate master data. |

# **11. Template authoring contract**

## **11.1 Placeholder syntax**

За MVP се използва ограничен placeholder DSL, а не arbitrary Python/Jinja execution в templates. Примерите по-долу са концептуални; имплементацията трябва да allowlist-ва операции.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>{{ company.name }}<br />
{{ contract.contract_number }}<br />
{{ trainer.display_name }}<br />
{{ money(contract.gross_fee, contract.currency) }}<br />
{{ date(contract.effective_from) }}<br />
{% for month in insurance.months %} ... {% endfor %}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Правило**         | **Изискване**                                                                |
|---------------------|------------------------------------------------------------------------------|
| No arbitrary code   | Template не може да извиква Python, filesystem, network или DB.              |
| Strict undefined    | Липсващ required placeholder = generation failure, не празен текст.          |
| Allowlisted filters | date, money, decimal, uppercase/lowercase ако са необходими.                 |
| Loop limits         | Само върху explicit arrays; guard against runaway rendering.                 |
| Escaping            | Text escaping за XML/DOCX internals; exporter-specific escaping for CSV/XML. |
| Locale              | bg-BG formatting централизирано; ISO internally.                             |
| Money               | Decimal, explicit currency; никога float formatting.                         |
| Dates               | Business date vs timestamp се различават; timezone only where relevant.      |

# **12. Rendering pipeline**

| **Step** | **Action**                                                         | **Failure code**               |
|----------|--------------------------------------------------------------------|--------------------------------|
| 1        | Resolve active template/exporter for document_type + date/context. | DOCUMENT_TEMPLATE_MISSING      |
| 2        | Build typed render context from domain service.                    | DOCUMENT_CONTEXT_INVALID       |
| 3        | Canonicalize + hash context references.                            | DOCUMENT_CONTEXT_HASH_FAILED   |
| 4        | Render source DOCX/official format.                                | DOCUMENT_RENDER_FAILED         |
| 5        | If required, convert DOCX → PDF in isolated worker.                | DOCUMENT_PDF_CONVERSION_FAILED |
| 6        | Validate MIME, non-empty output, page/file sanity and checksum.    | DOCUMENT_VALIDATION_FAILED     |
| 7        | Persist StoredFile + GeneratedDocument atomically with job result. | DOCUMENT_PERSIST_FAILED        |
| 8        | Finalize only after business command/approval.                     | DOCUMENT_FINALIZE_BLOCKED      |

## **12.1 DOCX → PDF**

- Conversion е server-side worker operation, не browser responsibility.

- Production image съдържа фиксирани fonts и renderer version.

- Не се допуска layout да зависи от font files от потребителския компютър.

- Template QA fixtures се render-ват в CI/release pipeline за regression detection.

# **13. Finalization, signing и evidence**

| **Случай**                       | **Модел**                                                                                                |
|----------------------------------|----------------------------------------------------------------------------------------------------------|
| Internal approval only           | GeneratedDocument FINAL + finalized_at/by.                                                               |
| Wet signature / external signing | Generated original FINAL; signed copy се качва като evidence StoredFile и се връзва към source/document. |
| External system receipt          | Evidence record съдържа external_reference, captured_at, file_id ако има.                                |
| Correction                       | Нова version_no; предходната FINAL става SUPERSEDED, не се overwrite-ва.                                 |
| Void                             | VOID command + reason + audit; файлът остава достъпен за authorized audit.                               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Recommended schema delta<br />
</strong>Добавяне на app.document_evidence: id, company_id, generated_document_id nullable, source_type/source_id, evidence_type, file_id, external_reference, captured_at/by, notes. Това решава подписани копия и submission receipts без смесване с GeneratedDocument.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **14. Official formats, LegalRuleSet и version pinning**

Документ subsystem не решава сам правната приложимост. Process service + LegalRuleSet определят дали даден document/export е required и коя версия на exporter/template е валидна. 11 — Legal Rules ще фиксира параметрите и applicability rules.

| **Rule**                  | **Изискване**                                                                        |
|---------------------------|--------------------------------------------------------------------------------------|
| Pin version               | Всеки regulated artifact пази template/exporter/schema version.                      |
| No runtime web dependency | Production generation не сваля „последния образец“ от интернет при всяко генериране. |
| Activation review         | Нова official template/exporter версия се активира след счетоводна/правна проверка.  |
| Historical stability      | Стар FINAL документ остава вързан към старата версия.                                |
| Machine schema validation | XML/CSV official payload се валидира срещу наличната schema/spec преди READY.        |

# **15. API и background jobs**

| **API/command**               | **Поведение**                                                                       |
|-------------------------------|-------------------------------------------------------------------------------------|
| POST /documents/generate      | Idempotent command; може да върне 202 BackgroundJob или existing GeneratedDocument. |
| GET /documents/{id}           | Metadata/read model; no unrestricted file URL.                                      |
| GET /documents/{id}/download  | Authorization + streaming; optional audit event.                                    |
| POST /documents/{id}/finalize | Checks business permission/state; immutable FINAL.                                  |
| POST /documents/{id}/void     | Reason required; audit.                                                             |
| POST /templates               | ADMIN upload draft template.                                                        |
| POST /templates/{id}/activate | Static+fixture validation; retire previous according to policy.                     |
| POST /document-evidence       | Upload/link signed copy or external receipt; if schema delta adopted.               |

> **Proof of concept (2026-10-20):** `GET /contracts/{id}/document` рендерира договора (docs/documents/01) с docxtpl (sandboxed Jinja, strict undefined, escaping) от `backend/documents/docx_templates/trainer_contract_v1.docx` при всяка заявка — без GeneratedDocument, без PDF и без съхранение. Попълват се само полетата, които системата пази; ЕГН, IBAN, банка, представляващ, място, формат и обем остават празните редове на образеца.

API names трябва да се хармонизират с 08; ако 08 няма общ /documents command set, тези endpoints се добавят в следваща minor revision без промяна на Process A/B business endpoints.

# **16. Security & privacy controls**

- Document files са CONFIDENTIAL/RESTRICTED според съдържанието и следват 09.

- Няма публични static URLs и directory listing.

- Filename/storage key не съдържа ЕГН/IBAN.

- Logs съдържат document_id, type, source id и checksum prefix, но не document body.

- Uploads: MIME allowlist, size limit, filename sanitization, malware scan hook if deployment supports it.

- Preview/download permissions са resource-scoped; company isolation is mandatory.

- Temporary render files се създават в private temp directory и се изтриват след job completion/failure.

# **17. Error handling, retries и cleanup**

| **Scenario**                                 | **Required behavior**                                                                   |
|----------------------------------------------|-----------------------------------------------------------------------------------------|
| Renderer crash                               | BackgroundJob FAILED; no FINAL document; temp files cleaned.                            |
| Duplicate request                            | Idempotency returns same result/job.                                                    |
| Storage write succeeds, DB transaction fails | Compensating cleanup marks orphan for deletion/reaper.                                  |
| DB row succeeds, final storage write fails   | Transaction must not publish FINAL; status remains failed/generated only if consistent. |
| PDF conversion timeout                       | Retry limited; no infinite retry. Keep source DOCX artifact only if policy allows.      |
| Template retired during job                  | Job uses pinned template_id resolved at command start.                                  |
| Source version changes before finalize       | Finalize checks source revision/hash; if invalid, require regenerate.                   |

# **18. Testing strategy**

| **Test class**     | **Minimum coverage**                                                                           |
|--------------------|------------------------------------------------------------------------------------------------|
| Unit               | Context builders, formatting filters, version resolver, filename sanitizer, context hash.      |
| Template contract  | Every ACTIVE template renders with canonical fixture; all required placeholders resolved.      |
| Golden file        | Selected outputs compared by normalized text/structure/checksum where deterministic.           |
| Visual regression  | DOCX/PDF key templates render to pages and are image-diff reviewed within tolerance.           |
| Integration        | Generate → store → finalize → download → supersede; idempotency and permissions.               |
| Security           | Cross-company download denied; path traversal filename; malicious upload types; log redaction. |
| Recovery           | Stored file checksum verification after backup restore.                                        |
| Official exporters | Schema validation + control totals + known fixture examples.                                   |

# **19. Acceptance criteria / Definition of Done**

| **ID**     | **Acceptance gate**                                                                                  |
|------------|------------------------------------------------------------------------------------------------------|
| DOC-AT-001 | TRAINER_CONTRACT се генерира от fixed source versions; повторен command не създава duplicate.        |
| DOC-AT-002 | Активен template не може да се редактира; нова промяна създава version_no +1.                        |
| DOC-AT-003 | FINAL GeneratedDocument не може да бъде overwrite/delete от стандартен UI.                           |
| DOC-AT-004 | Промяна на Trainer master data не променя стар FINAL договор.                                        |
| DOC-AT-005 | Missing required placeholder блокира generation с stable error.                                      |
| DOC-AT-006 | Cross-company file download връща 403/404 according to shared contract.                              |
| DOC-AT-007 | Checksum на downloaded/restored file съвпада със StoredFile.sha256.                                  |
| DOC-AT-008 | Signed evidence се пази отделно от generated original.                                               |
| DOC-AT-009 | Sales invoice/credit note се генерира само след Process A requirement resolver.                      |
| DOC-AT-010 | Official exporter е version-pinned и historical output не се променя след activation на нова версия. |
| DOC-AT-011 | Document generation failure не оставя visible FINAL artifact.                                        |
| DOC-AT-012 | Audit записва generate/finalize/void/evidence actions без plaintext restricted PII.                  |

# **20. Implementation order**

| **Step** | **Deliverable**                                                                                           |
|----------|-----------------------------------------------------------------------------------------------------------|
| 1        | DB delta: render_context_sha256/source_revision_json/supersedes_document_id + optional document_evidence. |
| 2        | StoredFile service + private filesystem/object storage adapter + SHA-256.                                 |
| 3        | DocumentTemplate repository/lifecycle + activation validator.                                             |
| 4        | Typed DocumentContextBuilder interfaces and registry.                                                     |
| 5        | DOCX renderer + PDF conversion worker + deterministic fonts.                                              |
| 6        | GeneratedDocument lifecycle + idempotent generation/finalization.                                         |
| 7        | Process B templates: contract → declaration → acceptance → calculation statement.                         |
| 8        | Official/exporter adapter framework + regulated artifacts.                                                |
| 9        | Process A SalesDocument renderer.                                                                         |
| 10       | Process C export artifacts + manifests.                                                                   |
| 11       | Evidence upload/link flow.                                                                                |
| 12       | Full template/visual/security/recovery test suite.                                                        |

# **21. Решения, които се считат за заключени в v0.1**

- Documents are outputs, never master data.

- Templates are versioned and immutable after ACTIVE.

- FINAL artifacts are immutable and checksum-addressed.

- No public document URLs.

- Official formats use versioned exporters/templates, never ad-hoc recreation.

- Signed evidence is separate from generated original.

- Renderer receives typed context; it does not query arbitrary database state.

- Correction = new version; historical artifact remains.

- Long-running generation uses BackgroundJob/idempotency contract from 06.

- Legal applicability lives in Process/LegalRuleSet, not in document template logic.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Следващ документ<br />
</strong>11 — Legal Rules &amp; Calculation Engine v0.1 трябва да опише versioned legal parameters, applicability matrix, monthly allocation rules, rounding, tax/insurance branches, deadlines и deterministic calculation interfaces.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>
