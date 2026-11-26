# Document forms (reference)

The blank forms the system has to produce, as received from the professor on 2026-10-15. They are
**reference copies**: never edited here and they contain no personal data. Working templates with
placeholders live in `backend/documents/docx_templates/` and are versioned there (spec 10 §4).

| File | Document type (spec 10 §8–10) | Process step | Status |
|---|---|---|---|
| `01_DOGOVOR_OBUCHITEL_FINAL_SHKOLA.docx` | `TRAINER_CONTRACT` | Assignment → prepare / sign contract | ✅ template `trainer_contract_v2.docx` (with ЕГН, IBAN, signatory, place), download on the assignment page |
| `02_DEKLARACIA_OSIGURITELEN_DANACHEN_STATUS_FINAL.docx` | `INSURANCE_DECLARATION` (+ tax instruction) | Once a contract exists, before the fee calculation (#40) | ✅ template `insurance_declaration_v2.docx` (with ЕГН), download on the assignment page |
| `03_PROTOKOL_IZVARSHENA_PRIETA_RABOTA_FINAL.docx` | `ACCEPTANCE_PROTOCOL` | COMPLETED → ACCEPTED | ✅ template `acceptance_protocol_v1.docx` (result ☒/☐, volume, ЕГН, signatory; the fee rows once the calculation is approved), download on the assignment page |
| `04_SIS_2026_FINAL.docx` | Сметка за изплатени суми (чл. 45, ал. 4 ЗДДФЛ) | Payout | later (needs the calculation, #41) |
| `05_D1_OFICIALEN_OBRAZEC_NAP.xlsx`, `05_D6_...` | Compliance D1 / D6 (spec 03 §11) | Monthly reporting | ✅ MVP: filled in on these forms per month on „Отчетност“ (UC-B9); templates `backend/documents/xlsx_templates/nap_d1_2024.xlsx`, `nap_d6_2024.xlsx`; NAP codes stay blank; the NAP upload files are later |
| `06-1.декларация чл. 55_201/` (PDF) | Declaration under чл. 55 ЗДДФЛ | Quarterly reporting | later |
| `07-Справка_73+ал.1+2025.doc` | Annual report under чл. 73, ал. 1 ЗДДФЛ | Yearly | later (convert to .docx first) |
| `08_DEKLARACIA_RODITEL_NASTOYNIK_FINAL.docx` | Parent / guardian declaration | Enrollment of a minor (Process A) | later |
| `08_PRILOZHENIE_1_USLOVIA_SOFTWARE_LICHNI_DANNI_SAGLASIA.docx` | Annex 1: terms, software, personal data, consents | Enrollment of a minor (Process A) | later |

## What the forms need that the system doesn't hold yet

- ~~ЕГН / ЛНЧ and IBAN of the trainer~~: added 2026-10-24 (required on the trainer, plain text for
  now, ADR-0001 decision 5); printed on 01 and 02.
- ~~The company's signatory, title, place of signing and notification e-mail~~: added 2026-10-24
  (company settings); printed on 01. The bank name is still a blank line.
- Per contract: **place of signing**, **format** (on site / online / mixed), **volume** (hours /
  sessions / modules), expected result, VAT treatment, recording consents (01, Annex 1).
- The declaration's once-per-declaration answers (self-insured, pension, reduced work capacity,
  Q4 advance tax) are stored on the declaration (#40, done).

## Note on legal values

`04_SIS_2026_FINAL.docx` prints 2026 thresholds (e.g. 4 049,43 EUR; 2 111,64 / 2 300,00 EUR maximum
insurable income). Templates must take such values from the versioned legal rule set (spec 11), never
from code or a fixed template text.
