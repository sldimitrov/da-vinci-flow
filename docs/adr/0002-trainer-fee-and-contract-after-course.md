# ADR-0002 — Trainer fee and civil contract after the course

**Status:** Accepted
**Date:** 2026-10-30 (team meeting 2026-10-29, [notes](../meetings/2026-10-29-team-meeting.md))
**Supersedes:** the assignment order in spec 03 §3.1–3.2 (contract before activation) and the
"gross fee typed in at contract preparation" step of spec 03 §7.1.

---

## 1. Context

Spec 03 assumed the classic order: assign a trainer → prepare and sign the civil contract with an
agreed gross fee → run the course → complete → accept → calculate taxes and insurance → pay.

The school pays its trainers a share of the course's revenue (50%). Before the course runs, that
revenue is only *expected*: participants enrol late, drop out, or pay late. Fixing the fee in a
contract before the course meant contracts based on numbers that later turn out wrong.

## 2. Decision

**The fee is calculated, and the contract is prepared, after the course is completed.**

New order of a `TrainerAssignment`:

| Step | Command | From → To | Main guards |
|---|---|---|---|
| 1 | Create assignment | — → `DRAFT` | Trainer ACTIVE; course not cancelled/archived; period within the course |
| 2 | Activate | `DRAFT` → `ACTIVE` | Service start date reached (no contract needed) |
| 3 | Complete | `ACTIVE` → `COMPLETED` | Explicit admin confirmation |
| 4 | Finalize acceptance (protocol 03) | `COMPLETED` → `ACCEPTED` | Result ACCEPTED or ACCEPTED_WITH_REMARKS |
| 5 | Approve the fee calculation | `ACCEPTED` → `CALCULATED` | Confirmed insurance declaration; shares on the course = 100%; accountant (`CALCULATION_APPROVE`) |
| 6 | Prepare the contract | `CALCULATED` → `CONTRACT_READY` | The gross fee is taken from the approved calculation |
| 7 | Sign the contract | `CONTRACT_READY` → `CONTRACTED` | Signing date not in the future |
| — | Cancel | `DRAFT` → `CANCELLED` | Reason required; only before the course runs |

Payout (`READY_FOR_PAYMENT`, `PAID`) and reporting (`REPORTED`) follow after `CONTRACTED`; they are
later scope (UC-B8, UC-B9).

### Fee rules
- **Basis:** the money **actually received** for the course — confirmed payments minus reversals —
  at the moment the calculation is created. Payments received **after approval do not change it**.
- **Trainers' part:** a company setting `trainer_fee_percent` (initially **50%**) of that basis.
- **Several trainers:** each assignment has a **share %** of the trainers' part; the shares of all
  live assignments on a course must add up to **100%** before any of them can be approved.
- `suggested_gross = received × trainer_fee_percent × share`. This is the **gross** fee.
- The suggestion can be **overridden** before approval, with a **required reason** (audited).
- The **accountant approves**; an approved calculation is locked. A correction before payout is a
  new version; the old one becomes SUPERSEDED (spec 03 §9.4).
- The **net** amount (recognised expenses, insurance, advance tax) is calculated from the gross and
  the confirmed declaration with a versioned legal rule set (spec 03 §9.2, spec 11). Until the
  accountant's verified examples (#14) are in, the calculation shows the gross and marks the net as
  pending; no legal values are written in code.

### Related
- The insurance declaration (form 02) can be filled any time after the assignment exists; the
  calculation is blocked until it is confirmed.
- Partial acceptance by percentage is not in the MVP; the override covers exceptions.

## 3. Consequences

- **Legal:** the trainer works without a signed contract until the course ends. The team accepts
  this for now; the contract text (form 01) is unchanged and is signed after the fact, with the
  real period of the service.
- **Data:** assignments created in the old order are re-seeded, not migrated (proof-of-concept data).
- **Code:** the state machine (`trainers/domain/assignment_flow.py`) changes order; new models for
  acceptance and fee calculation; the contract's gross comes from the calculation instead of a form.
- **Documents:** contract 01 and protocol 03 are produced at the end, typically in the same meeting.

## 4. Specs changed by this ADR
- Spec 03 §3.1–3.2 (order), §7.1 (fee source), §9 (basis = received revenue, shares, override).
- Spec 07: `fee_calculations` gains `revenue_received`, `fee_percent`, `share_percent`,
  `suggested_gross`, `override_reason`; `trainer_assignments.fee_share_percent`;
  `companies.trainer_fee_percent`.
- Use cases: UC-B3, UC-B5, UC-B6, UC-B7 and the overview diagrams.
