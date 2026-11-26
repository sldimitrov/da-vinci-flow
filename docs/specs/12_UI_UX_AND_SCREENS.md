**12 — UI / UX & SCREENS**

**Информационна архитектура, екрани, interaction contracts и визуални правила**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                                                        |
|----------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                                                                 |
| Статус               | Baseline за frontend implementation                                                                                                                 |
| Дата                 | 23.09.2026                                                                                                                                          |
| Приложение           | Internal VPN-only web application; desktop-first                                                                                                    |
| Потребители          | ADMIN / ACCOUNTANT; няма portal за курсисти или обучители                                                                                           |
| Родителски документи | 01 Architecture; 02 Domain; 03 Process B; 04 Process A; 05 Process C; 06 Shared Contracts; 07 DB; 08 API; 09 Security; 10 Documents; 11 Legal Rules |
| UI principle         | Next-action oriented; backend allowed_actions е authoritative; data-dense, calm, auditable.                                                         |
| Frontend stack       | Next.js + TypeScript; generated API client from OpenAPI; server/backend remains owner of business rules.                                            |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Главно правило<br />
</strong>UI не е втори business engine. Той визуализира state, blockers, allowed_actions и read models от API. Невалидна операция трябва да бъде невъзможна визуално, но backend винаги валидира повторно.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел и граници**

Този документ превръща domain/process/API спецификациите в конкретна frontend структура. Той дефинира navigation, screen inventory, page composition, действия, validation UX, таблици, филтри, privacy masking, accessibility, loading/error states и acceptance criteria. Не дефинира нови бизнес правила.

## **1.1 В обхвата**

- Application shell и global navigation.

- Екрани за Core, Process A, Process B и Process C.

- Общи UI patterns: list/detail/workspace/reconciliation/export/audit.

- Form behavior, validation, confirmations, masking и authorization-aware actions.

- Desktop responsive behavior, accessibility и keyboard use.

- Mapping между API read models/allowed_actions и visible UI controls.

## **1.2 Извън обхвата**

- Публичен сайт, LMS, присъствия, учебни материали и задачи.

- Портал за курсисти или обучители.

- Mobile-first приложение или native mobile app.

- Собствен accounting ERP UI.

- Редактиране на данъчни ставки директно от operational screens. LegalRuleSet admin е отделна защитена зона.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Design target<br />
</strong>Софтуерът е вътрешен административен инструмент. Приоритетът е точност, бърза ориентация, безопасни действия и traceability — не маркетингови ефекти.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **2. Потребители, роли и UX права**

| **Роля**              | **Основна работа в UI**                                                                               | **UX ограничения**                                                                 |
|-----------------------|-------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------|
| ADMIN                 | Курсове, курсисти, обучители, assignments, operational approvals, documents, users, audit, reporting. | Вижда повече navigation items; критични команди пак изискват guards/confirmations. |
| ACCOUNTANT            | Calculations, payouts, compliance, reporting periods, exports, reconciliation.                        | Няма operational edit права там, където Process specs го забраняват.               |
| SYSTEM/BACKGROUND     | Няма човешки UI session.                                                                              | В UI се вижда само резултатът/BackgroundJob/audit event.                           |
| Participant / Trainer | Няма login в MVP.                                                                                     | Никакъв portal, password reset или self-service screens.                           |

## **2.1 Permission-driven UI**

Frontend не hard-code-ва роля → бутон. API връща permission-derived allowed_actions в detail read model. UI показва само action-и, разрешени за текущия user и текущия state.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>allowed_actions = [<br />
"trainer_assignment.accept",<br />
"fee_calculation.preview",<br />
"document.generate"<br />
]<br />
<br />
UI: render buttons only from allowlisted action-to-component map.<br />
Backend: re-check permission + state guard on command.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **3. Информационна архитектура и navigation**

<img src="assets/12/media/image1.png" style="width:6.7in;height:0.89787in" />

*Фигура 1. Глобална информационна архитектура — Course е общ контекст, но процесите остават отделни.*

## **3.1 Primary navigation**

| **Група**            | **Menu items**                                                                               | **Visible to**                                                 |
|----------------------|----------------------------------------------------------------------------------------------|----------------------------------------------------------------|
| Начало               | Dashboard                                                                                    | ADMIN, ACCOUNTANT                                              |
| Курсове              | Courses                                                                                      | ADMIN, ACCOUNTANT read; edit според permission                 |
| Курсисти и приходи   | Участници; Записвания; Банков импорт; Reconciliation; Sales documents; Refunds/Cancellations | Главно ADMIN; ACCOUNTANT read/reconciliation според permission |
| Обучители и хонорари | Обучители; Възлагания; Плащания; Отчетност                                                   | ADMIN + ACCOUNTANT според permission                           |
| Фирмени отчети       | Dashboard; Reporting periods; Reconciliation center; Export center; Annual pack              | ADMIN, ACCOUNTANT                                              |
| Система              | Документи; Jobs; Audit; Users/Settings; Legal rules (restricted)                             | Permission-based                                               |

## **3.2 Navigation behavior**

- Persistent left sidebar на desktop; collapsed icon rail при width \< 1180 px.

- Breadcrumbs на detail/workspace screens: Module \> Entity \> Code/Name.

- Global search е v0.2; v0.1 използва module-specific search/filter.

- Active menu state идва от route, не от local component state.

- Unauthorized routes връщат 403 page; menu items се скриват, но това не е security control само по себе си.

# **4. Application shell и layout**

<img src="assets/12/media/image2.png" style="width:6.65in;height:0.51103in" />

*Фигура 2. Единен workspace pattern за detail screens.*

| **Region**             | **Contract**                                                                                                  |
|------------------------|---------------------------------------------------------------------------------------------------------------|
| Top bar                | Company context, environment badge (STAGING only), current user menu, session/logout, optional job indicator. |
| Sidebar                | Primary navigation; stable item order; badge counts only for actionable queues.                               |
| Page header            | Title, human code, status badge, breadcrumb, key metadata, contextual actions.                                |
| Content                | Max content width 1440 px; data tables may use full width; forms 720–900 px preferred.                        |
| Right context / banner | Blockers, warnings, next action or important state information; not used for decorative content.              |
| Footer                 | No business content; optional build/version string in staging/admin diagnostic view.                          |

## **4.1 Density**

- Compact tables and metadata panels; avoid oversized cards.

- Primary action must be visually obvious; at most one primary CTA per workflow area.

- Secondary actions use neutral buttons/overflow menu.

- Danger actions use explicit red styling + confirmation; never placed next to primary submit without spacing.

# **5. Visual system and components**

| **Token / component** | **Rule**                                                              |
|-----------------------|-----------------------------------------------------------------------|
| Primary               | Deep blue for navigation, headings, primary actions.                  |
| Success               | Green only for completed/validated/paid states.                       |
| Warning               | Amber for review-needed/non-blocking warnings.                        |
| Danger                | Red for blockers, destructive actions, failed jobs.                   |
| Neutral               | Gray for inactive/historical/secondary metadata.                      |
| Status badge          | Text + semantic color; never color alone.                             |
| Money                 | Right-aligned, fixed 2 decimals, explicit currency code.              |
| Dates                 | UI locale dd.mm.yyyy; API remains ISO 8601.                           |
| IDs                   | Human code shown by default; UUID only in diagnostics/copy action.    |
| Icons                 | Support meaning but do not replace action labels on critical actions. |

## **5.1 Typography**

- System sans-serif stack in web; minimum body 14 px, table body 13–14 px.

- Monospace only for IDs, hashes, technical payload snippets.

- Heading hierarchy must map to semantic HTML h1/h2/h3.

# **6. Global interaction contracts**

## **6.1 Forms**

| **Behavior**     | **Requirement**                                                                                               |
|------------------|---------------------------------------------------------------------------------------------------------------|
| Save model       | Explicit Save/Create button. No silent auto-save for financial/legal entities.                                |
| Dirty state      | Warn before route leave if unsaved changes exist.                                                             |
| Validation       | Client validation for usability; API validation authoritative. Field errors mapped by stable error path/code. |
| Submit           | Disable duplicate submit while request pending; idempotency key for idempotent command forms.                 |
| Success          | Toast + screen state refresh; create flows navigate to detail/workspace.                                      |
| Failure          | Inline summary at top + field errors; preserve user input.                                                    |
| Sensitive fields | Masked by default; reveal only if endpoint/permission explicitly supports it.                                 |

## **6.2 Confirmations**

- No confirmation for reversible navigation/filter actions.

- Confirmation required for destructive actions, locks, approvals, mark-paid, finalization, revoke/void, period lock, waive issue, and document finalization where specified.

- Confirmation text must state business consequence, not generic “Are you sure?”.

- High-risk action may require typed code/name only if accidental activation risk is material; do not overuse.

## **6.3 Next-action pattern**

Workspace screens calculate presentation from allowed_actions + blockers. The UI shows exactly one recommended primary action. Other valid actions remain secondary. If no action is possible, it explains why.

# **7. Screen inventory — Core**

| **ID** | **Route**             | **Screen**      | **Primary purpose**                                                        |
|--------|-----------------------|-----------------|----------------------------------------------------------------------------|
| UI-001 | /login                | Login           | Application authentication; VPN is prerequisite, not replacement.          |
| UI-002 | /                     | Home Dashboard  | Cross-process actionable overview; no accounting truth duplication.        |
| UI-010 | /courses              | Course List     | Search/filter course master.                                               |
| UI-011 | /courses/new          | Create Course   | Create minimal Course.                                                     |
| UI-012 | /courses/{id}         | Course Detail   | Common container: overview + links to enrollments and trainer assignments. |
| UI-020 | /users                | Users & Roles   | Restricted user administration.                                            |
| UI-021 | /audit                | Audit Explorer  | Append-only event search/read.                                             |
| UI-022 | /jobs                 | Background Jobs | Job status, retry eligibility, failure diagnostics.                        |
| UI-023 | /documents            | Documents       | GeneratedDocument search/version/download. MVP (2026-11-12): documents are rendered on download, not stored, so the page is the download history (DOCUMENT_DOWNLOADED / EXPORT_DOWNLOADED audit events). |
| UI-024 | /settings/legal-rules | Legal Rules     | Restricted rule lifecycle/admin, separated from operations.                |

## **7.1 Home Dashboard**

- Action queues: unmatched bank transactions, assignments with blockers, calculations awaiting approval, failed jobs, open reconciliation issues.

- Numbers are drill-down links; dashboard does not allow direct edit.

- No sensitive personal data in cards.

- If no queues: calm “Няма изискващи действие задачи” state.

## **7.2 Course Detail**

| **Tab**             | **Content**                                                           |
|---------------------|-----------------------------------------------------------------------|
| Overview            | Code, name, dates, status, aggregate counts/amounts with definitions. |
| Enrollments         | Linked Process A list; opens Enrollment workspace.                    |
| Trainer assignments | Linked Process B list; opens Assignment workspace.                    |
| Documents           | Course-level generated docs if any.                                   |
| Audit               | Course audit subset; read-only.                                       |

# **8. Process B screens — Обучители и хонорари**

| **ID** | **Screen**            | **Key content / action**                                                         |
|--------|-----------------------|----------------------------------------------------------------------------------|
| UI-B01 | Trainer List          | Search by code/name; status; active assignments count; create Trainer.           |
| UI-B02 | Trainer Detail        | Header code/name/masked ID; tabs Profile, Assignments, Documents, Audit.         |
| UI-B03 | Assignment List       | Course, trainer, period, fee, workflow status, blocker count, next action.       |
| UI-B04 | Assignment Workspace  | Main Process B workspace with tabs and one primary next action.                  |
| UI-B05 | Trainer Payout Queue  | Approved/ready payouts, due date, net amount, masked IBAN, reconciliation state. |
| UI-B06 | Compliance Center     | D1/D6/Art55/Art73 batches/status; links back to source assignments.              |
| UI-B07 | Calculation Review    | Component breakdown, month allocation, ruleset refs, compare versions, approve.  |
| UI-B08 | Contract Version View | Version lineage, generated files, signed evidence, superseded state.             |

## **8.1 Trainer Detail**

- Header: trainer code, full name, masked personal ID, status.

- IBAN masked. Reveal is not part of MVP unless Security spec later authorizes a dedicated audited action.

- “New assignment” appears only with permission and available Course selection.

- Documents tab groups files by source assignment/version, not by arbitrary folders.

## **8.2 Assignment Workspace**

| **Tab**      | **Content**                                                             | **Primary/secondary actions**            |
|--------------|-------------------------------------------------------------------------|------------------------------------------|
| Overview     | Course, trainer, service period, fee, status, blockers, next action.    | State commands from allowed_actions.     |
| Contract     | Contract versions, current signed evidence, files.                      | Create version; Generate; Mark signed.   |
| Declarations | Insurance declaration + service month grid; tax instruction.            | Create/confirm version.                  |
| Acceptance   | Completion and acceptance versions.                                     | Complete; Finalize acceptance.           |
| Calculation  | Draft/approved/superseded calculations, components and legal rule pins. | Preview; Calculate; Compare; Approve.    |
| Payout       | Net amount, due date, masked IBAN, linked bank transaction.             | Approve payout; Reconcile if allowed.    |
| Compliance   | D1/D6/Art55/Art73 links/status.                                         | Open relevant batch.                     |
| Documents    | Generated documents and evidence.                                       | Download/inspect; generation if allowed. |
| Audit        | Append-only event timeline.                                             | Read only.                               |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>UI invariant<br />
</strong>Assignment Workspace must never make the operator memorize the state machine. Show status, blockers and one “Следващо необходимо действие”.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **9. Process A screens — Курсисти и приходи**

| **ID** | **Screen**                  | **Key content / action**                                                             |
|--------|-----------------------------|--------------------------------------------------------------------------------------|
| UI-A01 | Participant List            | Search participant master; no portal credentials.                                    |
| UI-A02 | Participant Detail          | Identity/contact + enrollments; sensitive data minimized.                            |
| UI-A03 | Enrollment List             | Course, participant, payer, agreed price, paid/outstanding, workflow/payment status. |
| UI-A04 | Enrollment Workspace        | Commercial terms, plan, transactions/allocations, documents, cases, audit.           |
| UI-A05 | Bank Import                 | Upload/import history, parsing results, duplicate/error summary.                     |
| UI-A06 | Bank Reconciliation         | Unmatched transaction + ranked suggestions + allocation preview.                     |
| UI-A07 | Sales Documents             | Invoice/credit-note tasks and generated evidence where applicable.                   |
| UI-A08 | Cancellation / Refund Cases | Case lifecycle, amounts, reasons, approvals, linked transactions.                    |

## **9.1 Enrollment Workspace**

| **Zone**       | **Content**                                                                    |
|----------------|--------------------------------------------------------------------------------|
| Header         | Enrollment code, participant, Course, workflow status, derived payment badge.  |
| Commercial     | List price snapshot, discount, agreed price, payer.                            |
| Plan           | Installments: due date, amount, paid, outstanding, status.                     |
| Payments       | Related BankTransactions, allocations, free remainder.                         |
| Documents      | Sales document tasks and GeneratedDocuments.                                   |
| Cases          | Cancellation/refund cases.                                                     |
| Audit          | Critical timeline.                                                             |
| Primary action | Only the next valid business action: Activate / Allocate / Close / Cancel etc. |

## **9.2 Bank Reconciliation**

<img src="assets/12/media/image3.png" style="width:6.65in;height:0.35717in" />

*Фигура 3. Split-pane reconciliation pattern.*

- Left list: new/unmatched BankTransaction rows.

- Right: ranked suggestions with explicit reason signals; never opaque “AI match”.

- Allocation preview shows exactly which installment(s) receive which amount.

- Confirm creates allocation(s); until confirmation transaction remains unmatched unless trusted auto-match policy applies.

- Filters: date, amount, reference, bank account, status.

- Technical fingerprint is hidden by default; available in diagnostics.

# **10. Process C screens — Фирмени отчети**

| **ID** | **Screen**            | **Key content / action**                                                    |
|--------|-----------------------|-----------------------------------------------------------------------------|
| UI-C01 | Company Dashboard     | Period/currency/Course filters; KPI cards with definitions and drill-down.  |
| UI-C02 | Reporting Periods     | Period lifecycle, control totals, issues, Prepare review / Lock / Revision. |
| UI-C03 | Reconciliation Center | Issues by severity/type/status; resolve/waive; source links.                |
| UI-C04 | Export Center         | Profile + locked period; validate → generate → download → mark delivered.   |
| UI-C05 | Export Run Detail     | Control totals, row counts, hash, revision/profile schema version, lineage. |
| UI-C06 | Annual Pack           | Year/company completeness checklist + package generation.                   |

## **10.1 Company Dashboard KPI contract**

| **KPI**               | **UX rule**                                                                  |
|-----------------------|------------------------------------------------------------------------------|
| Received cash         | Tooltip defines included transaction/allocation state; drill to source list. |
| Outstanding           | Not mixed with overdue; currency-safe.                                       |
| Overdue               | Count + amount; drill to Enrollment list filtered overdue.                   |
| Trainer fees          | Explicit gross/approved definition; never ambiguous.                         |
| Payouts               | Paid vs due clearly separated.                                               |
| Contributions / tax   | Based on approved calculation/compliance facts; source drill-down.           |
| Reconciliation issues | BLOCKING/WARNING counts with direct link.                                    |

## **10.2 Reporting Period Lock**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Mandatory wording<br />
</strong>Show visibly: “Internal reporting lock — not statutory accounting close”. Lock confirmation must list blocking issue count, snapshot/control totals and consequence of creating later revisions.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **11. Shared operational screens**

## **11.1 Documents**

- Filter by type, entity, date, status, template version.

- List shows source entity link, created by/date, final/superseded state, file format.

- Download uses authorized API; storage path is never exposed.

- Signed/external evidence visually distinct from system-generated document.

## **11.2 Background Jobs**

| **Column**               | **Display**                                               |
|--------------------------|-----------------------------------------------------------|
| Type                     | Human label + technical job type in detail.               |
| Status                   | QUEUED/RUNNING/SUCCEEDED/FAILED/CANCELLED badge.          |
| Progress                 | Only when backend provides meaningful progress.           |
| Created/started/finished | Timestamps.                                               |
| Result                   | Link to generated export/document or error summary.       |
| Retry                    | Only if API returns retry allowed; idempotency preserved. |

## **11.3 Audit Explorer**

- Filters: actor, action, entity type/id, date range, request ID.

- Default view masks sensitive before/after values where required by 09 Security.

- No edit/delete controls.

- Entity detail screens can show scoped audit subset; full Audit Explorer is restricted.

## **11.4 Legal Rules Admin**

- Separate restricted area; never mixed into calculation review editable fields.

- List by dimension/effective range/state; detect overlap warnings.

- Rule detail shows sources, reviewers, parameter schema, impact references.

- Activation is high-risk confirmation and permission-gated.

# **12. Lists, tables, filters and search**

| **Pattern**    | **Contract**                                                              |
|----------------|---------------------------------------------------------------------------|
| Pagination     | Server-side cursor/page contract per 08; never load entire ledger tables. |
| Sort           | Only allowlisted fields; current sort visible in header.                  |
| Filters        | URL query params so view is shareable/bookmarkable inside VPN.            |
| Search         | Debounced 250–400 ms; minimum 2 chars for name/code search where useful.  |
| Column density | Default essential columns; optional column chooser may be v0.2.           |
| Row click      | Opens detail; buttons/links inside row stop propagation.                  |
| Bulk actions   | Avoid in MVP for financial/legal workflows unless explicitly specified.   |
| Export         | UI list export is not accounting export; label clearly if added later.    |

## **12.1 Table states**

- Loading: skeleton rows, preserve table header.

- Empty: explain why and offer a valid next action only when permitted.

- Error: retry control + request ID; do not clear filters.

- Stale page after command: refetch affected queries and show updated status.

# **13. Status, blockers and action presentation**

| **Element**               | **Rule**                                                                       |
|---------------------------|--------------------------------------------------------------------------------|
| Workflow status           | Badge with stable human translation; technical enum in tooltip only if useful. |
| Payment status            | Separate badge from Enrollment workflow status.                                |
| Blocker                   | Red panel with actionable explanation and link to missing source data.         |
| Warning                   | Amber, non-blocking; must not look like success.                               |
| Next action               | One primary CTA when available.                                                |
| Allowed secondary actions | Neutral buttons or overflow; order stable.                                     |
| Historical/superseded     | Gray styling + explicit “historical” label; never looks current.               |

## **13.1 Action disable vs hide**

- Hide actions user is never authorized to perform.

- For business-state blocked actions that are educationally useful, prefer showing a disabled action only if the reason is immediately visible.

- Never rely on disabled state as security; backend remains authoritative.

# **14. Validation, errors and notifications**

## **14.1 Error mapping**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>API error -&gt; UI<br />
400/422 validation -&gt; field errors + top summary<br />
401 session expired -&gt; login redirect + return URL<br />
403 forbidden -&gt; 403 page / action message<br />
404 not found -&gt; entity not found page<br />
409 conflict -&gt; stale/conflict modal + refetch option<br />
423/guard blocked -&gt; blocker panel with stable error code mapping<br />
5xx -&gt; generic failure + request_id + retry when safe</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **14.2 Toast policy**

- Success toast for completed command; not for every GET/filter.

- Warning toast only for transient operational warning; persistent blockers belong in page content.

- Error toast must not be the only error location.

- Never put EGN, IBAN or full sensitive payload in notifications.

## **14.3 Concurrency UX**

- Edit forms carry version/ETag token from read model.

- 409 STALE_VERSION shows “Данните са променени от друг потребител” and offers Reload.

- Do not silently overwrite local edits.

# **15. Security and privacy UX**

| **Data / action** | **UI rule**                                                                                                          |
|-------------------|----------------------------------------------------------------------------------------------------------------------|
| Personal ID       | Masked in lists and headers. Full value only in specifically authorized edit/detail context if business need exists. |
| IBAN              | Masked by default. No MVP reveal control unless security spec later explicitly enables audited reveal.               |
| Documents         | Download via authenticated API; no direct object-storage URLs.                                                       |
| Session           | Clear session-expiry handling; logout visible in user menu.                                                          |
| STAGING           | Prominent environment badge; production has no confusing “test” controls.                                            |
| Audit             | Show actor/action/time without leaking protected field values.                                                       |
| Copy              | Copy-sensitive-value buttons only where explicitly allowed; clipboard action audited if required later.              |

# **16. Accessibility and keyboard behavior**

- Target WCAG 2.1 AA for internal UI where practical.

- All form controls have programmatic labels; placeholder is not a label.

- Keyboard navigation for sidebar, tabs, forms, dialogs and tables.

- Visible focus indicator; no keyboard traps.

- Semantic button/link roles; clickable divs are prohibited.

- Status meaning is text + color/icon, never color alone.

- Dialog focus moves inside on open and returns to trigger on close.

- Errors are linked to fields and summarized in an aria-live region where appropriate.

- Tables use proper headers; sortable columns announce current sort.

# **17. Responsive behavior and supported clients**

| **Width**    | **Behavior**                                                                          |
|--------------|---------------------------------------------------------------------------------------|
| \>= 1440 px  | Full sidebar + full workspace; preferred.                                             |
| 1180–1439 px | Full/compact sidebar; tables may scroll horizontally.                                 |
| 1024–1179 px | Collapsed sidebar; two-column panels may stack; still fully supported.                |
| \< 1024 px   | Best-effort only in v0.1; no guarantee for complex reconciliation/calculation tables. |
| Mobile       | Not a supported operational target in MVP.                                            |

## **17.1 Browser baseline**

- Current stable Chrome/Edge are primary internal targets.

- Firefox/Safari basic compatibility should not be intentionally broken, but not primary acceptance targets unless organization requires them.

# **18. Frontend architecture contract**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>frontend/<br />
app/<br />
(auth)/login<br />
(app)/courses<br />
(app)/participants<br />
(app)/enrollments<br />
(app)/bank-reconciliation<br />
(app)/trainers<br />
(app)/trainer-assignments<br />
(app)/company-reports<br />
(app)/documents<br />
(app)/jobs<br />
(app)/audit<br />
features/<br />
courses/ participants/ enrollments/ trainers/ assignments/ reporting/<br />
components/<br />
ui/ domain/ tables/ forms/ status/<br />
lib/<br />
api-client/ permissions/ formatting/ query/</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **18.1 Data access**

- Generated TypeScript client from 08 OpenAPI is mandatory for production API calls.

- Use one query/cache layer consistently (e.g. TanStack Query) if adopted; no ad-hoc fetch scattered through components.

- Mutation success invalidates/refetches explicit query keys.

- No business arithmetic duplicated in React components. Derived display-only formatting is allowed.

## **18.2 Server vs client components**

Next.js routing/layout can use server components where convenient, but authenticated operational data access should follow one documented pattern. Interactive tables/forms/dialogs remain client components. Avoid architectural complexity that makes permission and cache behavior opaque.

# **19. Read model → Screen contract**

| **Read model element** | **UI usage**                                                                   |
|------------------------|--------------------------------------------------------------------------------|
| id / code              | Route identity + human label.                                                  |
| status                 | Badge and workflow context.                                                    |
| allowed_actions\[\]    | Action rendering and primary CTA selection.                                    |
| blockers\[\]           | Blocker panel; each item has code, human message, optional link/action.        |
| warnings\[\]           | Warning panel; never converted into blocker in frontend.                       |
| summary metrics        | Header/summary cards only; source drill-down when available.                   |
| version / etag         | Mutation concurrency token.                                                    |
| links / related IDs    | Navigation to related entity; frontend must not reconstruct IDs heuristically. |

## **19.1 Primary CTA selection**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>priority map is presentation-only and stable:<br />
1. required data completion<br />
2. required confirmation/acceptance<br />
3. calculation/review<br />
4. payout/reconciliation<br />
5. close/lock<br />
<br />
If backend supplies explicit next_action, use it. UI never invents an action not present in allowed_actions.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **20. Key screen acceptance criteria**

| **Screen**           | **Minimum acceptance criteria**                                                                                                       |
|----------------------|---------------------------------------------------------------------------------------------------------------------------------------|
| Course Detail        | Shows course identity, dates/status and linked enrollments/assignments without duplicating edit logic.                                |
| Assignment Workspace | Current status, blockers and exactly one primary next action; all tabs load from read models; sensitive fields masked.                |
| Calculation Review   | Shows component breakdown, allocation/rule references, version state; approve requires permission + confirmation + concurrency token. |
| Enrollment Workspace | Shows agreed price, installments, paid/outstanding and related allocations; no manual derived-balance edit field.                     |
| Bank Reconciliation  | Cannot create double allocation; preview precedes confirm; unmatched remains explicit.                                                |
| Reporting Period     | Cannot Lock with blocking issues; lock confirmation states internal/non-statutory meaning.                                            |
| Export Center        | Only locked period eligible; validate before generate; run history immutable and downloadable by authorized user.                     |
| Audit Explorer       | Read-only; filters work; protected data not leaked.                                                                                   |

# **21. UI test strategy**

| **Test layer** | **Required tests**                                                                          |
|----------------|---------------------------------------------------------------------------------------------|
| Component      | Status badges, money/date formatting, masked values, blockers, action bar.                  |
| Form           | Validation mapping, dirty-state warning, server errors, double-submit prevention.           |
| Permissions    | Unauthorized menu/action hidden; direct route/API failure handled.                          |
| Workflow       | allowed_actions produce correct CTA; blocked state explanation.                             |
| E2E Process B  | Create trainer → assignment → contract/declaration → accept → calculate → approve → payout. |
| E2E Process A  | Create enrollment → plan → import bank transaction → allocate → close/refund path.          |
| E2E Process C  | Prepare period → reconcile → lock → export.                                                 |
| Accessibility  | Keyboard, focus, labels, contrast checks on critical screens.                               |
| Security UX    | Session expiry, 403, masked sensitive values, document download auth.                       |

# **22. Implementation order — frontend vertical slices**

| **Step** | **Deliverable**                                                                             |
|----------|---------------------------------------------------------------------------------------------|
| 1        | Application shell: auth gate, sidebar, top bar, route protection, error boundaries.         |
| 2        | Shared UI kit: buttons, fields, badges, tables, dialogs, blocker/action panels, formatters. |
| 3        | Course list/create/detail vertical slice.                                                   |
| 4        | Trainer list/detail + Assignment list/workspace Overview.                                   |
| 5        | Assignment Contract/Declarations/Acceptance tabs.                                           |
| 6        | Calculation Review + approval UX.                                                           |
| 7        | Payout/Compliance/Documents/Audit tabs.                                                     |
| 8        | Participant/Enrollment list + Enrollment workspace.                                         |
| 9        | Bank Import + Reconciliation split-pane.                                                    |
| 10       | Cancellation/Refund/Sales document flows.                                                   |
| 11       | Company Dashboard + Reporting Periods.                                                      |
| 12       | Reconciliation Center + Export Center + Annual Pack.                                        |
| 13       | Jobs/Documents/Audit global screens.                                                        |
| 14       | Legal Rules restricted admin.                                                               |
| 15       | Accessibility, keyboard, responsive and E2E hardening.                                      |

# **23. Locked decisions in v0.1**

- Desktop-first internal UI; no participant/trainer portal.

- Persistent navigation grouped by business process.

- Course is shared context, not a separate business process UI silo.

- Detail workflows use the common Workspace pattern.

- One primary next action; backend allowed_actions is authoritative.

- No manual editing of derived financial totals.

- Sensitive identifiers and IBAN are masked by default.

- Reconciliation uses explicit allocation preview and confirmation.

- Process C cannot edit Process A/B source amounts.

- Legal rules admin is separated and highly restricted.

- Tables are server-paginated/filterable and preserve filter state in URL.

- UI does not duplicate tax/insurance formulas or workflow guards.

# **24. Open items for v0.2**

- Global cross-entity search.

- Saved views / user-specific table column presets.

- Optional MFA enrollment UI if chosen in Security v0.2.

- Audited sensitive-value reveal if a concrete business need is approved.

- Notification center / email reminders if operational need is confirmed.

- Mobile read-only dashboard if later required.

# **25. Definition of Done — 12 UI/UX**

1.  Every screen in the inventory has a canonical route, role/permission contract and purpose.

2.  Workflow screens expose status, blockers, allowed actions and one primary next action.

3.  Critical forms have validation, concurrency and error behavior defined.

4.  Privacy masking and document-download behavior align with 09 Security.

5.  Process A/B/C UI cannot create a second source of truth.

6.  Frontend implementation can be decomposed into the vertical slices in section 22.

7.  Acceptance tests cover critical workflows and accessibility basics.

8.  No business rule required for implementation remains only implied by visual design.
