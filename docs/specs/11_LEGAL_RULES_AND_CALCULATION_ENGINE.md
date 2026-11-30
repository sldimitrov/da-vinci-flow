**11 — LEGAL RULES & CALCULATION ENGINE**

**Версионирани правни правила, калкулации, срокове и deterministic engine**

Техническа спецификация • v0.1

| **Параметър**        | **Стойност**                                                                                                                   |
|----------------------|--------------------------------------------------------------------------------------------------------------------------------|
| Версия               | 0.1                                                                                                                            |
| Статус               | Baseline за implementation + accountant/legal sign-off before production                                                       |
| Дата на проверка     | 23.09.2026                                                                                                                     |
| Юрисдикция           | България (BG)                                                                                                                  |
| Родителски документи | 01 Architecture; 02 Domain; 03 Process B; 05 Process C; 06 Shared Contracts; 07 DB; 08 API; 09 Security; 10 Documents          |
| Source of truth      | LegalRuleSet + immutable calculation snapshots; UI никога не hard-code-ва ставки/срокове.                                      |
| Основен принцип      | Rule selection by effective date; calculation must be reproducible years later with exactly the same inputs and rule versions. |
| Production gate      | Нито един LegalRuleSet не става ACTIVE без двойна проверка: счетоводител + ADMIN approval и source references.                 |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Важно<br />
</strong>Този документ е софтуерна спецификация, а не самостоятелно счетоводно/правно становище. Текущите 2026 стойности по-долу са проверени спрямо официални източници на НАП/НОИ към 23.09.2026, но production activation изисква счетоводна проверка.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **1. Цел, граници и принципи**

Legal Rules subsystem превръща законови/подзаконови параметри и приложимост в versioned machine-readable правила. Calculation Engine използва само explicit inputs + pin-нати правила и произвежда immutable FeeCalculation snapshot. Той не чете „последни ставки“ от интернет по време на калкулация и не разчита на UI формули.

- Една историческа калкулация трябва да е 100% възпроизводима.

- Всеки параметър има effective_from/effective_to и source reference.

- Различните месеци в един договор могат да използват различни rule versions.

- Payment-date rules (напр. withholding/deadlines) се pin-ват отделно от service-month rules.

- Правни факти и декларации от обучителя са inputs; engine не ги „предполага“.

- Няма binary floating point за пари, ставки или бази.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Precedence<br />
</strong>При конфликт между по-ранна process спецификация и 11 по отношение на legal applicability/calculation, 11 е authoritative. По-специално: няма production default „дели поравно по месеци“, освен ако активният RuleSet/contract allocation policy го разрешава изрично.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **2. Правни източници и source governance**

| **Source class**     | **Примери**                                  | **Как се използва**                                                         |
|----------------------|----------------------------------------------|-----------------------------------------------------------------------------|
| Primary law          | ЗДДФЛ, КСО, ЗЗО, годишни бюджетни закони     | Нормативно основание; source_ref + article/section.                         |
| Secondary regulation | Наредба Н-13 и официални schema/номенклатури | Формати, deadlines, insured type, export rules.                             |
| Official guidance    | НАП/НОИ официални страници/разяснения        | Operational interpretation and current parameters; never overrides statute. |
| Internal approval    | Счетоводител/ADMIN sign-off                  | Активира конкретна machine rule version after verification.                 |

## **2.1 SourceReference model**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>SourceReference {<br />
authority: "NRA" | "NSSI" | "LAW" | "OTHER_OFFICIAL",<br />
title: string,<br />
url_or_identifier: string,<br />
legal_basis: string | null,<br />
retrieved_at: timestamp,<br />
effective_note: string | null,<br />
sha256_or_snapshot_ref: string | null<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

RuleSet activation should store source metadata, not scrape live websites at calculation time. Optional source snapshots may be archived where licensing/operations allow; at minimum store title, URL/identifier, retrieved_at and reviewer notes.

# **3. LegalRuleSet data model**

| **Field**              | **Type**                    | **Rule**                                                    |
|------------------------|-----------------------------|-------------------------------------------------------------|
| id                     | UUID                        | PK                                                          |
| jurisdiction           | TEXT                        | BG in v0.1                                                  |
| code                   | TEXT                        | human stable code, e.g. BG-CIVIL-2026-08                    |
| version_no             | INTEGER                     | monotonic within code family                                |
| effective_from         | DATE                        | inclusive                                                   |
| effective_to           | DATE nullable               | inclusive/NULL open end; no overlap for same rule dimension |
| status                 | DRAFT/REVIEW/ACTIVE/RETIRED | only ACTIVE selectable                                      |
| parameters             | JSONB                       | typed validation required                                   |
| applicability          | JSONB                       | declarative predicates; no arbitrary code                   |
| source_refs            | JSONB/child rows            | official sources                                            |
| approved_by_accountant | UUID nullable               | required for ACTIVE                                         |
| approved_by_admin      | UUID nullable               | required for ACTIVE                                         |
| activated_at           | TIMESTAMPTZ nullable        | audit                                                       |

## **3.1 Rule dimensions**

| **Dimension**    | **Effective key**        | **Examples**                                                 |
|------------------|--------------------------|--------------------------------------------------------------|
| INCOME_TAX       | payment/acquisition date | recognized expense %, PIT %, Q4 withholding                  |
| SOCIAL_INSURANCE | service month            | compulsory applicability, pension/UPF components, max income |
| HEALTH_INSURANCE | service month            | rate/split and applicability                                 |
| THRESHOLDS       | service month            | minimum wage threshold, maximum insurable income             |
| REPORTING        | payment/report period    | D1/D6/Art55/Art73 due-date and payload rules                 |
| DOCUMENT         | event/payment date       | whether SlPS/other document is required                      |

<img src="assets/11/media/image1.png" style="width:6.75in;height:0.57589in" />

# **4. Verified 2026 reference parameters (BG)**

Следващите стойности са reference fixtures за QA и seed data. Те не се embed-ват в frontend/backend constants; зареждат се като versioned rule parameters и се активират след approval.

| **Параметър**                  | **Период / условие**        | **Проверена стойност**                                    | **Official basis**                                  |
|--------------------------------|-----------------------------|-----------------------------------------------------------|-----------------------------------------------------|
| Recognized expense rate        | Извънтрудово правоотношение | 25%                                                       | НАП: граждански договор / чл. 29, ал. 1, т. 3 ЗДДФЛ |
| Advance PIT rate               | Обичайна облагаема база     | 10%                                                       | НАП: граждански договор                             |
| Minimum monthly wage threshold | 01.01–31.12.2026            | 620.20 EUR                                                | НОИ: лица без трудово правоотношение                |
| Max monthly insurable income   | 01.01–31.07.2026            | 2,111.64 EUR                                              | НОИ / ЗБДОО 2026                                    |
| Max monthly insurable income   | 01.08–31.12.2026            | 2,300.00 EUR                                              | НОИ / ЗБДОО 2026                                    |
| Health contribution total      | 2026                        | 8.0%                                                      | НАП: здравно осигуряване                            |
| Health split                   | 2026, payer-withheld case   | 4.8% payer / 3.2% person                                  | НАП: здравно осигуряване                            |
| Q4 withholding                 | Income acquired in Q4       | No payer withholding unless recipient requests in writing | НАП: граждански договор                             |
| Q4 withheld tax deadline       | If valid written request    | 31 January next year                                      | НАП: граждански договор                             |
| Art. 73(1)                     | Annual payer report         | 28 February (next working day when applicable)            | НАП: Art.73 information                             |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Contribution rates<br />
</strong>Pension/UPF component rates and splits must be loaded from the official annual contribution table / KSO rule source and approved as rule parameters. The engine supports them as components; this v0.1 intentionally does not rely on a UI constant or an unverified copied table.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **5. Calculation input contract**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>CalculationRequest {<br />
company_id, assignment_id, calculation_date, payment_date?,<br />
contract_snapshot { gross_amount, currency, service_start, service_end, allocation_policy },<br />
trainer_snapshot { birth_date_or_pension_bucket, resident_status, ... },<br />
insurance_declaration_version,<br />
tax_instruction_version,<br />
service_month_facts[],<br />
explicit_overrides[] // only approved exception mechanism<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Input group** | **Required facts**                                                                                                                      |
|-----------------|-----------------------------------------------------------------------------------------------------------------------------------------|
| Contract        | gross amount, currency, service period, signed version, explicit allocation policy if contract supplies one                             |
| Month facts     | insured on other ground, other insurable income, self-insured declaration, pensioner/social opt-in if applicable, health-relevant facts |
| Tax instruction | self-insured declaration to payer; Q4 written withholding request; tax residency/other special facts if supported                       |
| Rules           | active/pinned rule set per month and payment date                                                                                       |
| Payment context | actual/planned acquisition date, quarter, year                                                                                          |

# **6. Deterministic calculation pipeline**

<img src="assets/11/media/image2.png" style="width:6.85in;height:0.46337in" />

| **Step**             | **Output**                             | **Invariant**                                                        |
|----------------------|----------------------------------------|----------------------------------------------------------------------|
| 1\. Validate         | complete input snapshot                | No missing required month/declaration facts.                         |
| 2\. Gross & expenses | taxable/insurance pre-base             | Decimal only; recognized expense rule pinned.                        |
| 3\. Allocation       | amount by service month                | Policy is explicit and recorded.                                     |
| 4\. Applicability    | insurance flags per month              | Self-insured/pension/other-ground branches separate.                 |
| 5\. Ceiling          | insurable base per month               | Other income consumes max ceiling first according to legal priority. |
| 6\. Components       | employee/payer contribution components | Each component has rate, base, amount, rule ref.                     |
| 7\. Tax              | tax base + withheld tax                | Self-insured and Q4 rules applied.                                   |
| 8\. Totals           | net amount + employer total cost       | Sum of component rows; no recomputation in UI.                       |
| 9\. Snapshot         | details_snapshot + rule pins           | APPROVED version immutable.                                          |

# **7. Income allocation across service months**

Allocation is legally sensitive because insurance is monthly. The engine therefore treats allocation as a first-class policy and records the exact result. It must never silently divide by month count merely because a contract spans several months.

| **Policy code**                 | **Meaning**                                            | **Production rule**                                                                      |
|---------------------------------|--------------------------------------------------------|------------------------------------------------------------------------------------------|
| LAST_MONTH                      | The whole fee is income of the last service month      | MVP default, decided by the product owner 2026-11-05 (ADR-0003); accountant to confirm (#14). |
| CONTRACT_EXPLICIT               | Contract/annex has explicit amount per month or period | Preferred when available; sums must equal post-expense allocatable amount.               |
| ACCOUNTANT_APPROVED_EQUAL_MONTH | Equal allocation across intersected calendar months    | May be activated only when accountant/legal review confirms it for the contract pattern. |
| ACCOUNTANT_MANUAL               | Accountant enters month amounts with reason            | Requires approval + audit; sums must reconcile.                                          |
| CUSTOM_RULE_VERSION             | Rule adapter for a legally defined method              | Must be versioned, tested and source-referenced.                                         |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Change to Process B v0.1<br />
</strong>03 described equal-by-service-month as baseline. 11 replaces that assumption with explicit policy selection. No calculation may proceed if allocation policy is unresolved.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **8. Social insurance applicability engine**

<img src="assets/11/media/image3.png" style="width:5.8in;height:6.0295in" />

The diagram shows the principal payer-side decision path for work without employment relationship. Health insurance is evaluated by a separate rule dimension; pensioner status must not automatically suppress health contributions.

| **Fact / branch**                          | **Engine behavior**                                                                                                                                                                 |
|--------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Self-insured and valid written declaration | Payer does not withhold/pay social contributions for this civil-contract payment; income is handled in the person’s final self-insurance calculation according to applicable rules. |
| Insured on other ground in month           | Civil-contract income is subject to compulsory pension insurance regardless of amount, subject to monthly maximum and priority of other income.                                     |
| Not insured on other ground                | Compulsory pension insurance only when monthly remuneration after activity expenses reaches the legally defined threshold (2026: MMW 620.20 EUR).                                   |
| Pensioner                                  | Social pension insurance is voluntary according to KSO branch; engine requires explicit opt-in fact where payer-side contribution is to apply.                                      |
| Other insured income                       | Consumes maximum monthly insurable income before civil-contract income according to legal priority.                                                                                 |
| No room under maximum                      | Civil-contract insurable base may be zero for that month; calculation must still retain source facts and reason code.                                                               |

# **9. Contribution component model**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>ContributionComponentResult {<br />
month, component_code,<br />
applicability: REQUIRED | NOT_REQUIRED | SELF_INSURED | VOLUNTARY_NOT_SELECTED,<br />
base_amount,<br />
total_rate, person_rate, payer_rate,<br />
person_amount, payer_amount,<br />
rule_set_id, source_ref,<br />
reason_code<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Component family** | **Examples**           | **Notes**                                                              |
|----------------------|------------------------|------------------------------------------------------------------------|
| DOO_PENSION          | Pension fund component | Birth cohort/UPF choice may change component/rate.                     |
| DZPO_UPF             | Universal pension fund | Applies to eligible persons unless legally redirected/choice changes.  |
| HEALTH               | Health insurance       | 2026 total 8%; payer/person split in payer-withheld branch is 4.8/3.2. |
| OTHER                | Future legal component | Engine extensible; never add as ad-hoc column in FeeCalculation.       |

Rates live in normalized rule parameters, not in code branches. A new annual rate must be deployable by seed/config migration + approval without rewriting the arithmetic engine, unless the legal formula itself changes.

# **10. Monthly maximum and income priority**

For persons with income on multiple insurance grounds, the civil-contract income is last in the relevant priority order described by NSSI. The engine therefore calculates available monthly headroom before applying civil-contract base.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>available_headroom = max(0, max_monthly_insurable_income - prior_priority_insurable_income)<br />
contract_insurable_base = min(candidate_contract_base, available_headroom)</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Validation**                        | **Behavior**                                                                       |
|---------------------------------------|------------------------------------------------------------------------------------|
| other_insurable_income \< 0           | Reject input.                                                                      |
| other_insurable_income \> max ceiling | Allow fact but headroom = 0; flag INPUT_ABOVE_MAX for review.                      |
| rule ceiling changes mid-contract     | Select ceiling by each service month.                                              |
| unknown other income                  | Block approval if applicability depends on it; DRAFT calculation may show blocker. |

# **11. Tax engine**

## **11.1 Standard payer-withholding branch**

For an ordinary non-self-insured recipient paid by an enterprise, advance tax is generally determined by the payer. Tax base is built from taxable income after recognized expenses and deductible mandatory personal contributions according to the applicable rule set; the rate is 10% for the verified 2026 baseline.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>taxable_income = gross_acquired - recognized_expenses<br />
advance_tax_base = taxable_income - deductible_person_mandatory_contributions<br />
withheld_tax = round_rule(advance_tax_base * pit_rate)</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

## **11.2 Self-insured recipient**

When the recipient is a self-insured person and has properly declared this fact to the payer, the payer-side tax/contribution obligations differ: the recipient determines/pays the advance tax under the applicable rule. The engine must return payer_withheld_tax = 0 with reason SELF_INSURED_RECIPIENT and preserve the declaration version.

## **11.3 Fourth quarter**

For income acquired in Q4, the payer does not withhold advance tax by default. A CONFIRMED written instruction requesting withholding switches the branch; when tax is withheld under that choice, the payer declaration/payment deadline is 31 January of the following year according to the current NRA guidance.

| **Quarter condition** | **Written request**             | **Payer withheld tax**                   |
|-----------------------|---------------------------------|------------------------------------------|
| Q1–Q3                 | N/A                             | YES when standard payer branch applies   |
| Q4                    | NO / absent                     | NO                                       |
| Q4                    | YES, confirmed before payment   | YES                                      |
| Any                   | Self-insured declaration branch | NO by payer; recipient-side rule applies |

# **12. Rounding and numeric precision**

| **Area**           | **Rule**                                                                                                                     |
|--------------------|------------------------------------------------------------------------------------------------------------------------------|
| Money storage      | PostgreSQL NUMERIC; application Decimal; never float.                                                                        |
| Rates              | Decimal fractions with sufficient precision, e.g. NUMERIC(12,8).                                                             |
| Intermediate bases | Keep higher precision than final currency; do not round after every generic arithmetic op unless legal/export rule requires. |
| Component amount   | Rounding policy is versioned per component/export requirement.                                                               |
| Totals             | Sum already-rounded legal component amounts where official format expects component-level rounding.                          |
| Currency           | EUR baseline for 2026 company operations; currency is explicit in every monetary aggregate.                                  |
| Audit              | details_snapshot stores raw Decimal strings, rounded values and policy code.                                                 |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Golden rule<br />
</strong>Rounding is part of the law/export contract, not a formatting concern. Changing a rounding policy requires a new rule version and regression fixtures.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **13. Due-date engine**

Due dates are calculated by a dedicated service from event dates and Reporting rules. UI never constructs deadlines. The engine supports base date, period end, statutory day, weekend/holiday adjustment policy and source reference.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>DueDateResult {<br />
obligation_type, period_key,<br />
trigger_date, statutory_due_date, adjusted_due_date,<br />
adjustment_reason, rule_set_id, source_ref<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Obligation**                             | **Trigger / baseline**                                                                                                                                |
|--------------------------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------|
| D1 for civil-contract insured person       | Driven by payment and the applicable N-13 rule; current NRA calendar shows filing after month of payment for persons without employment relationship. |
| D6                                         | Built/submitted according to N-13 alongside/for the relevant declared contributions; aggregate scope is batch-level.                                  |
| Art.55 Q1–Q3                               | End of month following acquisition quarter under current NRA civil-contract guidance.                                                                 |
| Art.55 Q4 with written withholding request | 31 January following year.                                                                                                                            |
| Art.73(1)                                  | 28 February following year, adjusted to next working day when the deadline falls on non-working day.                                                  |

Exact D1/D6 date algorithm must be validated against the active version of N-13 before production. The system stores the obligation rule version so historical reminders remain explainable.

# **14. Compliance payload derivation**

| **Output**   | **Source facts**                                                                 | **Rule ownership**                       |
|--------------|----------------------------------------------------------------------------------|------------------------------------------|
| D1 item      | Approved FeeCalculation month component + person identity/export fields          | ReportingRule + official exporter schema |
| D6 aggregate | Approved/paid eligible contribution results aggregated for company/report period | ReportingRule + batch builder            |
| Art.55       | Actually withheld advance tax by quarter                                         | Tax rule + payment/acquisition date      |
| Art.73       | Actually paid annual income + withheld tax + mandatory contributions             | Annual reporting rule + payout facts     |

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>No duplicate accounting truth<br />
</strong>ComplianceBatch is a derived/reporting snapshot. It may freeze values for submission, but it never becomes a second independent source of the underlying fee/tax/contribution facts.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **15. Rule applicability language**

MVP should use a safe declarative predicate model, not arbitrary Python expressions stored in the database.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>ApplicabilityPredicate = AND/OR of allowlisted fields and operators:<br />
payment_quarter == 4<br />
self_insured == true<br />
insured_other_ground == false<br />
pensioner == true<br />
service_month &gt;= 2026-08-01<br />
birth_cohort == AFTER_1959<br />
No eval(), no dynamic imports, no SQL fragments.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Operator**  | **Allowed examples**             |
|---------------|----------------------------------|
| eq / neq      | enum, boolean, integer bucket    |
| lt/lte/gt/gte | dates, Decimal thresholds        |
| in            | enum allowlist                   |
| exists        | optional declaration/source fact |
| and/or/not    | bounded nesting depth            |

# **16. Rule activation and change management**

| **State** | **Meaning**                                                                                     |
|-----------|-------------------------------------------------------------------------------------------------|
| DRAFT     | Being entered; never used for official calculation.                                             |
| REVIEW    | Sources attached; automated validations pass; awaiting reviewers.                               |
| ACTIVE    | Selectable for calculations in effective range.                                                 |
| RETIRED   | Not selected for new calculations; historical pins remain valid.                                |
| REVOKED   | Exceptional state for erroneous rule data; new calculations blocked and impact report required. |

## **16.1 Activation checks**

- No overlapping ACTIVE rule ranges for same jurisdiction + dimension + selector key.

- All required source references present.

- Automated parameter schema validation passes.

- Golden calculation fixtures pass.

- Accountant approval recorded.

- ADMIN activation recorded with audit event.

- If replacing an ACTIVE rule retroactively, system runs impact analysis against non-final and final calculations.

# **17. Calculation lifecycle and immutability**

| **Status**       | **Allowed**                                                                                    |
|------------------|------------------------------------------------------------------------------------------------|
| DRAFT            | Can be recalculated while source facts/rules are not locked; no payout.                        |
| READY_FOR_REVIEW | Deterministic result generated; blockers resolved.                                             |
| APPROVED         | Immutable snapshot; payout may be created.                                                     |
| SUPERSEDED       | Historical calculation replaced by later approved version before payout where workflow allows. |
| VOID             | Invalidated by exceptional correction workflow; retained for audit.                            |

## **17.1 Snapshot minimum**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>details_snapshot = {<br />
input_versions,<br />
rules_selected_by_month,<br />
payment_rule_set,<br />
allocation_policy + month allocations,<br />
contribution_components[],<br />
tax_steps[],<br />
rounding_steps[],<br />
totals,<br />
warnings/blockers,<br />
engine_version<br />
}</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

# **18. Error and blocker catalog**

| **Code**                         | **Severity**              | **Meaning**                                                           |
|----------------------------------|---------------------------|-----------------------------------------------------------------------|
| LEGAL_RULE_NOT_FOUND             | BLOCK                     | No ACTIVE rule for required effective date/dimension.                 |
| LEGAL_RULE_OVERLAP               | BLOCK                     | More than one matching ACTIVE rule.                                   |
| INSURANCE_FACTS_INCOMPLETE       | BLOCK                     | Missing required month facts.                                         |
| ALLOCATION_POLICY_UNRESOLVED     | BLOCK                     | No approved month allocation policy.                                  |
| OTHER_INCOME_UNKNOWN             | BLOCK/REVIEW              | Cannot safely determine monthly headroom.                             |
| Q4_TAX_INSTRUCTION_MISSING       | INFO/REVIEW               | No withholding request; engine follows default no-withholding branch. |
| SELF_INSURED_DECLARATION_MISSING | BLOCK if branch requested | Self-insured treatment cannot be applied without declaration.         |
| ROUNDING_RULE_MISSING            | BLOCK                     | No explicit rounding policy for component/export.                     |
| SOURCE_UNAPPROVED                | BLOCK                     | Rule has not passed activation review.                                |
| CALCULATION_STALE                | BLOCK                     | Source contract/declaration version changed since DRAFT calculation.  |

# **19. API / service interfaces**

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th>POST /api/v1/trainer-assignments/{id}/calculations/preview<br />
POST /api/v1/trainer-assignments/{id}/calculations<br />
POST /api/v1/fee-calculations/{id}/approve<br />
GET /api/v1/fee-calculations/{id}<br />
GET /api/v1/legal-rules/resolve?dimension=...&amp;date=...<br />
POST /api/v1/admin/legal-rule-sets<br />
POST /api/v1/admin/legal-rule-sets/{id}/submit-review<br />
POST /api/v1/admin/legal-rule-sets/{id}/activate</th>
</tr>
</thead>
<tbody>
</tbody>
</table>

| **Interface rule** | **Requirement**                                                                             |
|--------------------|---------------------------------------------------------------------------------------------|
| Preview            | No persistent APPROVED result; returns selected rules, calculations, warnings and blockers. |
| Create calculation | Idempotent by assignment + source versions + rule pins + allocation policy.                 |
| Approve            | ACCOUNTANT permission; optimistic lock; audit.                                              |
| Rule admin         | ADMIN + restricted permission; never exposed to ordinary operator.                          |
| Resolve endpoint   | Returns rule IDs/metadata, not unrestricted source JSON with sensitive admin notes.         |

# **20. Test strategy — legal and arithmetic**

| **Test class**  | **Required coverage**                                                                             |
|-----------------|---------------------------------------------------------------------------------------------------|
| Unit arithmetic | Every formula, rate application, ceiling, tax base, split, rounding.                              |
| Branch matrix   | Self-insured × other-ground × pensioner × Q4 choice × ceiling headroom.                           |
| Effective-date  | 31 Jul → 1 Aug 2026 max-income change; year boundaries; overlapping service months.               |
| Allocation      | Explicit, approved equal-month, manual; exact reconciliation to allocatable amount.               |
| Golden fixtures | Accountant-approved examples with expected component-by-component result.                         |
| Property tests  | No negative net due to arithmetic; contributions never exceed permitted base; totals reconcile.   |
| Regression      | New RuleSet must not change historical pinned calculation.                                        |
| Compliance      | D1/D6/Art55/Art73 builders reconcile to approved calculation/payment snapshots.                   |
| Security/audit  | Only permitted roles can activate rules/approve calculations; sensitive facts redacted from logs. |

# **21. 2026 acceptance fixtures — minimum**

| **Fixture** | **Scenario**                                                              | **Expected assertions**                                                           |
|-------------|---------------------------------------------------------------------------|-----------------------------------------------------------------------------------|
| LR-2026-01  | Non-self-insured; insured on other ground; service month Jun 2026         | Mandatory pension branch; max ceiling 2,111.64 EUR; 25% expense rule.             |
| LR-2026-02  | Same, service month Sep 2026                                              | Max ceiling 2,300.00 EUR.                                                         |
| LR-2026-03  | Not insured on other ground; post-expense monthly amount below 620.20 EUR | No compulsory pension payer contribution for that month.                          |
| LR-2026-04  | Not insured on other ground; amount at/above 620.20 EUR                   | Compulsory pension branch.                                                        |
| LR-2026-05  | Self-insured valid declaration                                            | No payer social contributions; payer tax branch suppressed per self-insured rule. |
| LR-2026-06  | Q4 payment, no written withholding request                                | withheld_tax = 0.                                                                 |
| LR-2026-07  | Q4 payment, confirmed written request                                     | withheld_tax uses 10% rule; Art55 deadline = 31 Jan next year.                    |
| LR-2026-08  | Other insured income already equals max ceiling                           | Civil-contract insurable base = 0.                                                |
| LR-2026-09  | Historical approved calc from Jul, rule table updated Aug                 | Historical calc unchanged and still points to July RuleSet.                       |

# **22. Official source register — verified for v0.1**

The following official sources were consulted for the baseline. URLs are recorded for rule-review traceability; production seed should store retrieval timestamps and reviewer confirmation.

**НАП — Граждански договор:** https://nra.bg/wps/portal/nra/taxes/godishen-danak-varhu-dohdite/grazhdanski-dogovor/

**НАП — Авансов данък / друга стопанска дейност:** https://nra.bg/wps/portal/nra/taxes/godishen-danak-varhu-dohdite/avansov-danak-varhu-dohodite/

**НОИ — Осигуряване на лицата, работещи без трудови правоотношения:** https://www.noi.bg/osiguriteli/osiguryavane_osiguriteli/osiguryavane-na-litsata-raboteshti-bez-trudovi-pravootnosheniya/

**НОИ — Обхват на осигуряването / income priority:** https://www.noi.bg/osiguriteli/obhvat-na-osiguryavaneto/

**НАП — Размер на здравноосигурителните вноски:** https://nra.bg/wps/portal/nra/osiguryavane/zdravno-osiguryavane/razmer-osiguritelni-vnoski/

**НАП — Размер на вноските за ДОО:** https://nra.bg/wps/portal/nra/osiguryavane/darzhavno-obshtestveno-osiguryavane-doo/razmer-osiguritelni-vnoski-doo

**НОИ — Наредба Н-13:** https://www.noi.bg/wp-content/uploads/naredba_N_13.pdf

**НОИ — 2026 max/min insurance update from 1 Aug 2026:** https://www.noi.bg/dohod01082026/

# **23. Implementation order**

| **Step** | **Deliverable**                                                                                                                 |
|----------|---------------------------------------------------------------------------------------------------------------------------------|
| 1        | DB delta: LegalRuleSet dimensions/parameters/source references/approval fields; contribution component result storage strategy. |
| 2        | Typed parameter schemas + rule resolver with effective-date and overlap validation.                                             |
| 3        | Source/activation workflow + ADMIN/ACCOUNTANT permissions + audit.                                                              |
| 4        | Month generator + allocation-policy subsystem.                                                                                  |
| 5        | Insurance applicability resolver + maximum-income headroom.                                                                     |
| 6        | Contribution component calculator (rates fully data-driven).                                                                    |
| 7        | Tax engine incl. self-insured and Q4 branches.                                                                                  |
| 8        | Rounding engine + calculation details snapshot.                                                                                 |
| 9        | Due-date engine + reporting rule resolver.                                                                                      |
| 10       | Compliance derivation adapters and reconciliation tests.                                                                        |
| 11       | Golden fixtures approved by accountant.                                                                                         |
| 12       | Production activation of 2026 rule sets only after accounting sign-off.                                                         |

# **24. Decisions locked in v0.1**

- Legal rates and thresholds are data, not source-code constants.

- Rule selection is effective-date based and historical calculations pin rule IDs.

- Calculation Engine is deterministic and Decimal-only.

- Allocation across service months is explicit; no silent equal split.

- Self-insured treatment requires a valid declaration version.

- Social and health insurance applicability are separate rule dimensions.

- Other insurable income consumes monthly maximum before civil-contract income according to legal priority.

- Q4 withholding requires explicit confirmed instruction when the standard no-withholding rule applies.

- Compliance outputs are derived from approved calculation/payment facts.

- Rule activation requires accountant + ADMIN approval and official source references.

- Changing rules never mutates an APPROVED historical calculation.

<table>
<colgroup>
<col style="width: 100%" />
</colgroup>
<thead>
<tr class="header">
<th><strong>Следващ документ<br />
</strong>12 — UI / UX &amp; Screens v0.1 should translate the stable domain/process/API contracts into concrete navigation, pages, forms, table columns, next-action UX, validation messages and permission-aware actions.</th>
</tr>
</thead>
<tbody>
</tbody>
</table>
