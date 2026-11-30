# Proof of concept — Process B data entry

**Status:** active (started 2026-10-07)
**Goal:** show the core of Process B working end to end in the UI, early, on synthetic data.

## Demo scenario (exit criterion)

An admin signs in, creates a **course** and a **trainer**, **assigns** the trainer to the
course with a gross fee and service period, fills in and confirms the trainer's
**insurance declaration** month by month, moves the assignment through its statuses
to COMPLETED, and every change is visible as an **audit event**.

## Steps

| Step | Issue | Visible result | Iteration | Status |
|---|---|---|---|---|
| 0 | #23 | Frontend ↔ backend connected (dev proxy, OpenAPI, typed TanStack Query client); dashboard shows backend status | 1 | done |
| 1 | #36, #37 (+ #34) | Login/logout, user in the top bar; AuditEvent helper | 2 | done |
| 2 | #18 | Courses: list + create | 2 | done |
| 3 | #38 | Trainers: list + create + detail | 3 | done (PR #51) |
| 4 | #39 | Assignment with statuses and allowed actions | 3 | done (simplified contract, flow to COMPLETED + cancel) |
| 5 | #40 | Insurance declaration, monthly table, confirm | 3 | done (+ DOCX of forms 01 and 02) |

Also built along the way (not in the original steps): Process A participants, enrollments and
payment tracking (PRs #49, #50).

Next goal after this plan: fee calculation preview and approval (#41), blocked on the
accountant's verified worked examples (#14).

Decided for #41 (2026-10-21): the trainer's **gross** fee is suggested as **50% of the course's total
revenue**, as an editable suggestion when the contract is prepared; the 50% is a company setting, not
code. The net amount is then calculated from the gross fee and the confirmed declaration.

## Kept even in the proof of concept

Session login, company scoping, an audit event for every change, business rules only in
backend services, money as decimal, transitions only through service commands, tests and
CI for every step.

## Deliberately deferred (tracked in #42)

Idempotency keys, optimistic concurrency, contract documents and signing, background
worker (#26), field-level encryption of ЕГН/IBAN (ADR-0001 decision 5; trainers are entered
**without** these until then), bank import, D1/D6 compliance, Process A, full E2E suite.

This deviates from the milestone order in spec 19 on purpose (earlier visible UI for
Process B). Nothing deferred may be skipped for production.

## Rules for every step

- Read the referenced spec sections in the issue before coding.
- Backend: models, services, selectors and views in separate modules; thin views.
- Frontend: data only through the generated client and TanStack Query.
- Synthetic data only.
