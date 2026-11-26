# Team decisions 2026-10-29 — implementation plan

**Status:** active (started 2026-10-30)
**Source:** [meeting notes](../../meetings/2026-10-29-team-meeting.md), [ADR-0002](../../adr/0002-trainer-fee-and-contract-after-course.md)

| Phase | Scope | Status |
|---|---|---|
| 0 | Record the decisions: meeting notes, ADR-0002, use cases (overview, UC-B3/B5/B6/B7) | done |
| 1 | Quick UI: poster blue `#003A9C` + gold `#F8B820` (active menu, current step; gold buttons dropped 2026-10-30); hide pension and reduced-capacity questions in the declaration (default Не, migration trainers 0005) | done |
| 2 | New assignment order (activate without contract → complete → accept → calculate → contract → sign); acceptance + protocol 03; fee calculation (gross: 50% of received × share, override with reason, accountant approval); contract fee from the calculation; demo data | done (migrations core 0006, trainers 0006) |
| 2b | Net amount from a versioned legal rule set (spec 11): "Правни правила" screen (admin drafts, accountant activates), whole fee in the last service month (was an equal monthly split until 2026-11-05), planned payment date, "where each euro goes" table | done (ADR-0003; migrations legal 0001–0002, trainers 0007); values to be confirmed by the accountant (#14) |
| 3 | Student certificates: CRT-YYYY-NNNN, completed course + fully paid, ZIP of DOCX per course | waiting for the certificate design |
| 4 | Excel (.xlsx) export of Курсисти and Обучители: filtered rows, masked ЕГН/IBAN, audited | done (openpyxl; list read permission) |
| 2c | Paid and reported marked by hand (no payout object, no bank reconciliation): Договорено → Платено (payment date) → Отчетено (per assignment or per month on „Отчетност“); D1/D6 month by the actual payment date once paid; „Одит“ list and „Документи“ download history from the audit trail | done (ADR-0004; migration trainers 0008) |
| — | Trainer role: read-only, own courses and participants | after the core flow works |

## Rules kept
Same as every step: business rules only in backend services, audit for every change, money as decimal,
tests and CI for every phase, synthetic data only.
