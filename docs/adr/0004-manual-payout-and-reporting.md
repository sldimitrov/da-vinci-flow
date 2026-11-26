# ADR-0004 — Paid and reported are marked by hand (MVP of spec 03 §10–11)

**Status:** Accepted
**Date:** 2026-11-12 (decided by the product owner)
**Builds on:** [ADR-0002](0002-trainer-fee-and-contract-after-course.md), [ADR-0003](0003-legal-rule-sets-and-net-fee.md),
UC-B8, UC-B9.

---

## 1. Context

Spec 03 §10 plans a payout object (PLANNED → approved → READY_FOR_PAYMENT) that is reconciled with an
outgoing bank transaction before the assignment is PAID, and §11 plans compliance packages whose
acceptance makes it REPORTED. The team will not import bank statements or track NAP submissions: the
trainer is paid outside the system, and D1 / D6 are filed with the accountant's own software. Without
these steps, assignments stopped at CONTRACTED.

## 2. Decision

- **CONTRACTED → PAID** with "Отбележи като платено" and the **payment date** (`paid_on`, not in the
  future). Permission `PAYOUT_CONFIRM`. The amount is the approved calculation's net; it is not stored again.
- **PAID → CONTRACTED** ("Отмени плащането") for a payment marked by mistake, with a required reason.
  The audit trail keeps both events.
- **PAID → REPORTED** once D1 / D6 are filed: per assignment, or for the whole month from „Отчетност“
  (every PAID fee in that month's export; repeating it marks nothing). Permission `COMPLIANCE_WRITE`.
  `reported_at` is stored.
- **READY_FOR_PAYMENT is not used** (kept in the enum and the DB constraint). The steps shown are
  Договорено → Платено → Отчетено.
- **The D1 / D6 month** of a paid fee is the month of `paid_on`; an unpaid fee still goes by the
  planned payment date (ADR-0003, UC-B9).
- No payout table, no bank reconciliation, no compliance packages (spec 03 §10.3, §11; spec 13).

Migration trainers 0008: `trainer_assignments.paid_on`, `reported_at`, the constraints
`ck_trainer_assignments__paid_on_set` and `ck_trainer_assignments__reported_at_set`, index
`ix_tr_assign__paid_on`.

## 3. Consequences

- `POST /trainer-assignments/{id}/mark-paid`, `/undo-payment`, `/mark-reported`, `POST /compliance/mark-reported`
  replace `/trainer-assignments/{id}/payout` and `/payouts/*` for the MVP (spec 08).
- Every mark is audited (`ASSIGNMENT_PAID`, `ASSIGNMENT_CONTRACTED` with the reason, `ASSIGNMENT_REPORTED`).
- A wrong payment date is fixed by undoing the payment and marking it again.
- The СИС (образец 04) and a reported fee that must be corrected stay open (UC-B8, UC-B9).
