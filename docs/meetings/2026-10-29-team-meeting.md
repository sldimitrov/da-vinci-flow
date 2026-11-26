# Team meeting — 2026-10-29

Decisions taken by the team and confirmed by the product owner (Slavi Dimitrov) in a follow-up
Q&A on 2026-10-30. Where a decision changes a specification, the ADR or spec section is linked;
those documents are the source of truth from now on.

## 1. Trainer fee and civil contract after the course
→ [ADR-0002](../adr/0002-trainer-fee-and-contract-after-course.md)

- The **fee calculation and the civil contract happen after the course is completed**, to avoid
  working with expected instead of received payments.
- New order of an assignment: **assign → activate (from the start date, no contract needed) →
  complete → accept the work (protocol 03) → calculate the fee → prepare the contract with that fee
  → sign**. Payout and reporting to НАП stay after signing (later scope).
- An assignment can be **cancelled only before the course runs** (DRAFT).
- The **insurance declaration** can be filled any time after the assignment exists; the
  **calculation is blocked until it is confirmed**.
- **Partial acceptance** (form 03 "прието частично ___ %") is **not in the MVP**; a manual fee
  override with a reason covers exceptions.
- Existing local assignments made in the old order are **re-seeded**; no data migration.

## 2. How the fee is calculated
→ ADR-0002, [UC-B7](../use-cases/process-b/UC-B7-fee-calculation.md)

- Basis: **money actually received** for the course (confirmed payments minus reversals) at the
  moment of calculation. Payments arriving **after approval are ignored**.
- The trainers' part is a **company setting**, currently **50%**, and it is the **gross** fee.
  The net is calculated from it (recognised expenses, insurance, advance tax) using the confirmed
  declaration and a versioned legal rule set (spec 03 §9, spec 11) — the net part waits for the
  accountant's verified examples (#14).
- **Several trainers on a course** share the trainers' part by a **share % per assignment**
  (all shares on a course = 100%).
- Anyone with access can **preview**; the **accountant approves**, which locks the calculation.
- The suggested gross can be **overridden** before approval, **with a required reason** (audited).

## 3. Student certificates
- Generated for **every participant of a completed course whose enrollment is fully paid**
  (unpaid participants get theirs once they pay).
- **One click per course → a ZIP of DOCX** certificates; also downloadable per enrollment.
- Each certificate has a **unique number (CRT-2026-0001)** and is recorded, so it can be verified
  and reissued with the same number.
- The design comes from the existing certificate image (to be uploaded); a DOCX template is built
  from it.

## 4. Excel exports
- **Курсисти** and **Обучители** lists, as **.xlsx**.
- The export contains **exactly the filtered rows** shown on screen (all pages).
- **ЕГН / IBAN stay masked** in exports, as on screen; every export is audited.

## 5. Trainer role (later)
- A read-only role for trainers, seeing **only their own courses and those participants**.
- Built **after the core flow** (assign → … → contract) works end to end.

## 6. Interface
- Brand colours from the marketing poster: main blue **#003A9C**, gold **#F8B820**.
- Gold is used for: the **active menu item marker**, the **current step** in the assignment progress
  bar, and the **main call-to-action buttons**.
- **Update 2026-10-30:** gold buttons were dropped — buttons are blue again (green for confirmations).
  Gold stays only on the active menu marker and the current step.

## 7. Insurance declaration (form 02)
- The questions **"отпусната пенсия"** (with its date and the ДОО choice) and **"намалена
  работоспособност"** are **removed from the screen**; both are stored as **Не** by default and the
  document prints "☒ Не ми е отпусната пенсия" and "☒ Не декларирам такова обстоятелство".
- The **IV-quarter advance tax** question stays.

## Order of work
1. Quick UI updates (colours, declaration fields).
2. New assignment order + acceptance + calculation (gross) + contract at the end.
3. Certificates (after the design is uploaded).
4. Excel exports.
5. Later: net calculation (#14), Trainer role.

## Open follow-ups
- Upload the certificate design (.webp) → DOCX template.
- Accountant's verified calculation examples (#14) for the net amount.
- Encryption of ЕГН/IBAN before any shared or production deployment (ADR-0001 decision 5).
