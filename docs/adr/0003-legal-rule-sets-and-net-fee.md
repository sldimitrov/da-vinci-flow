# ADR-0003 — Legal rule sets and the net fee calculation (MVP of spec 11)

**Status:** Accepted
**Date:** 2026-11-03 (decisions by the product owner in the planning session of the same day)
**Builds on:** [ADR-0002](0002-trainer-fee-and-contract-after-course.md) (gross fee after the course),
spec 11 (legal rules and calculation engine), spec 07 §8.4 / §6.8.

---

## 1. Context

ADR-0002 calculates the trainer's **gross** fee. The **net** amount — recognized expenses, social and
health contributions, advance tax — depends on legal values that change every year (and even mid-year:
the 2026 maximum insurable income changes on 1 August). Spec 11 requires these values to be **data, not
code**, versioned, approved and pinned by every calculation. The product owner found a public 2026
civil-contract calculator whose values match spec 11 §4, and asked for the values to be stored "in a
safe place where we can easily edit them afterwards".

## 2. Decision

### Storage and editing
- A `legal` app with **`LegalRuleSet`** (table `legal_rule_sets`): code, version, validity
  (`valid_from`–`valid_to`), status **DRAFT → ACTIVE → RETIRED**, typed `parameters` (JSON), source
  notes and a **checksum** of the canonical parameters.
- **Admin** (`SETTINGS_WRITE`) creates a new version (a DRAFT copy) and edits it on the
  **"Правни правила"** screen — a form per value (percents as %, money as €), not raw JSON.
- The **accountant** (`CALCULATION_APPROVE`) **activates** it. Activation checks the values and that
  no other ACTIVE set overlaps the period; the previous ACTIVE version of the same code becomes RETIRED.
- An ACTIVE or RETIRED row is **never changed**. Every calculation pins the rule set it used (id +
  checksum), so approved calculations never change when the law does (spec 11 LR-2026-09).
- Seed: migration `legal/0002` creates **BG-CIVIL-2026-01** (01.01–31.07.2026, max 2 111,64 €) and
  **BG-CIVIL-2026-08** (01.08–31.12.2026, max 2 300 €) as **DRAFT** — 25% expenses, 10% tax, minimum
  wage 620,20 €, pension 6,58% / 8,22%, UPF 2,2% / 2,8%, health 3,2% / 4,8% (person / payer). The
  accountant reviews and activates them (#14). The demo seed activates them.

### Calculation (spec 11 §6, `trainers/domain/net_fee.py`, pure)
1. **Months:** the whole gross is income of the **last service month** (`LAST_MONTH`; the earlier
   months are kept in the breakdown with 0). The accountant may enter other month amounts **with a
   reason** (`ACCOUNTANT_MANUAL`). *Changed 2026-11-05 (product owner): the fee is for the last month of
   the work done. Until then the default was an equal split (`EQUAL_MONTH`); calculations made before
   keep it, an approved calculation is never recalculated.*
2. Per month: recognized expenses; income after them.
3. Contributions: **self-insured** → none (the person pays); **insured elsewhere** → always, up to the
   monthly maximum minus the other insurable income; **not insured elsewhere** → only from the minimum
   wage up. Rates by **birth cohort** (born after 1959; earlier → blocked until rates are added). The
   birth date comes from the ЕГН, or is entered on the trainer for an ЛНЧ.
4. Advance tax on the **planned payment date** (default today + 14 days): none for a self-insured
   person; none in **Q4** without the trainer's written request (declaration form 02).
5. Net = gross − personal contributions − tax; company cost = gross + payer contributions.
6. Each component rounded half-up to the cent (`HALF_UP_CENT`, the rule set's rounding policy).

The result and a per-month breakdown are stored in the calculation (`fee_calculations` net columns +
`details_snapshot.net`); the UI shows **"where each euro goes"** rows built by the backend.

## 3. MVP simplifications versus spec 11
- **One rule set covers all dimensions** for its period (spec 11 §3.1 splits income tax, social, health,
  thresholds). Insurance looks the set up by service month, tax by payment date — the keys of §3.1 are kept.
- Statuses DRAFT/ACTIVE/RETIRED only (no REVIEW/REVOKED); one accountant activation (no separate admin
  approval); no declarative applicability predicates — the branches are fixed in the engine and only the
  values are data.
- No due-date engine and no compliance payloads yet (spec 11 §13–14).
- Contribution results live in `details_snapshot`, not in a separate table, until D1/D6 need them.

## 4. Consequences
- A change in the law = a new rule-set version + activation; no deployment.
- The fee can't be calculated until a rule set is ACTIVE for every service month and the payment date
  (`LEGAL_RULE_NOT_FOUND`); a 2027 rule set must be added before courses run into 2027.
- Open for the accountant (#14): confirm the values, the per-component rounding (the public calculator
  shows 844,14 € for 1 000 € where half-up rounding gives 844,13 €), the whole fee in the last service
  month (it decides the minimum-wage check and the monthly maximum), and the rates for people born before 1960.
