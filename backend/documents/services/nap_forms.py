"""Fill the official NAP forms D1 (образец 1) and D6 (образец 6) as Excel (UC-B9, decided 2026-11-05).

The templates are the official 2024 forms (docs/documents/05_D1_…, 05_D6_…), copied to xlsx_templates/
and versioned there (spec 10 §4). The cell addresses below were read from the forms' boxes (borders);
a new version of a form is a new template file and a new cell map, never an edit of this one.

Only what the system knows is filled in. Since 2026-11-17 that includes the codes for a civil contract
(D1 т. 12 вид осигурен 14, D6 т. 8 вид плащане 4) and D6 т. 18 (last day of the payment month); since
2026-12-06 D1 т. 1 код корекция 0. The other NAP codes (economic activity, 5.1, …), days and hours stay
blank for the accountant. Every workbook
also gets a „Данни“ sheet with the source rows, so each number on the forms can be traced to an assignment
and calculation.
"""
from __future__ import annotations

from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.workbook import Workbook
from openpyxl.worksheet.cell_range import CellRange
from openpyxl.worksheet.worksheet import Worksheet

from documents.services.spreadsheet import xlsx_table_write

if TYPE_CHECKING:
    from trainers.domain.compliance_reports import D1Form, D6Column, SourceTable

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / 'xlsx_templates'
D1_TEMPLATE = 'nap_d1_2024.xlsx'
D6_TEMPLATE = 'nap_d6_2024.xlsx'
VALUE_FONT = Font(name='Arial', size=10, bold=True)
SMALL_VALUE_FONT = Font(name='Arial', size=8, bold=True)
CENTER = Alignment(horizontal='center', vertical='center')
LEFT = Alignment(horizontal='left', vertical='center')
RIGHT = Alignment(horizontal='right', vertical='center')


class D1Cells:
    """Образец 1. Character boxes are a start cell + count on one row; amounts are (row, whole, cents)."""

    CORRECTION_CODE = ('U', 4, 1)  # 1. Код корекция
    MONTH = ('Z', 4, 2)            # 2. Месец
    YEAR = ('AG', 4, 4)            # 3. Година
    COMPANY_CODE = ('AR', 4, 13)   # 4. Код на задълженото лице (ЕИК)
    PERSONAL_ID = ('U', 8, 10)     # 5. ЕГН / ЛНЧ
    LAST_NAME = 'AP8'              # 6. Фамилия
    INITIALS = ('D', 12, 2)        # 7. Инициали
    INSURED_TYPE = ('H', 12, 2)    # 12. Вид осигурен
    INSURABLE_BASE = (22, 'Y', 'AB')     # 21. Осигурителен доход
    PENSION_PAYER = (22, 'AH', 'AK')     # 22. ДОО без ТЗПБ — за сметка на осигурителя
    PENSION_PERSON = (22, 'AM', 'AP')    #                  — за сметка на осигуреното лице
    HEALTH_PAYER = (22, 'AU', 'AX')      # 22.1. Здравно в/у т. 21 — за сметка на осигуряващия
    HEALTH_PERSON = (22, 'AZ', 'BC')     #                         — за сметка на осигуреното лице
    UPF_PAYER = (34, 'AH', 'AK')         # 26. УПФ — за сметка на осигурителя
    UPF_PERSON = (34, 'AM', 'AP')        #         — за сметка на осигуреното лице


class D6Cells:
    """Образец 6. Four columns (7.1–8.4) of 9 boxes each, starting at these columns."""

    COMPANY_CODE = ('AK', 5, 13)   # 1. Код на задълженото лице (ЕИК)
    NAME = 'K8'                    # 2. Наименование
    EMAIL = 'G10'                  # 4. E-mail
    COLUMN_STARTS = ('N', 'W', 'AF', 'AO')
    PAYMENT_TYPE = (7, 13, 2)      # 8. Вид плащане: 2 cells (offset from the column start, row, width)
    PERIOD_ROW = 14                # 9. Месец (2 boxes) и година (4 boxes)
    PENSION_ROW = 16               # 10. Дължими вноски за ДОО
    UPF_ROW = 20                   # 12. ДЗПО в УПФ
    HEALTH_ROW = 24                # 14. Здравно осигуряване
    PAYMENT_DATE_ROW = 33          # 18. Дата на изплащане (ддммгггг, 8 boxes)
    WIDTH = 9


def nap_d1_render(*, company_code: str, forms: list[D1Form], source: SourceTable) -> bytes:
    """One D1 sheet per person and month; with no forms, one blank form with the company code."""
    workbook = load_workbook(TEMPLATES_DIR / D1_TEMPLATE)
    template = workbook.active
    titles: set[str] = set()
    for form in forms:
        sheet = workbook.copy_worksheet(template)
        sheet.title = _unique_title(f'D1 {form.sheet_title}', titles)
        _boxes(sheet, D1Cells.CORRECTION_CODE, form.correction_code)
        _boxes(sheet, D1Cells.COMPANY_CODE, company_code)
        _boxes(sheet, D1Cells.MONTH, f'{form.month:%m}')
        _boxes(sheet, D1Cells.YEAR, f'{form.month:%Y}')
        _boxes(sheet, D1Cells.PERSONAL_ID, form.personal_id or '')
        _put(sheet, D1Cells.LAST_NAME, form.last_name.upper(), LEFT)
        _boxes(sheet, D1Cells.INITIALS, form.initials)
        _boxes(sheet, D1Cells.INSURED_TYPE, form.insured_type)
        _amount(sheet, D1Cells.INSURABLE_BASE, form.insurable_base)
        _amount(sheet, D1Cells.PENSION_PAYER, form.pension.payer)
        _amount(sheet, D1Cells.PENSION_PERSON, form.pension.person)
        _amount(sheet, D1Cells.HEALTH_PAYER, form.health.payer)
        _amount(sheet, D1Cells.HEALTH_PERSON, form.health.person)
        _amount(sheet, D1Cells.UPF_PAYER, form.upf.payer)
        _amount(sheet, D1Cells.UPF_PERSON, form.upf.person)
    if forms:
        workbook.remove(template)
    else:
        template.title = 'D1'
        _boxes(template, D1Cells.COMPANY_CODE, company_code)
    return _with_source(workbook, source)


def nap_d6_render(*, company_code: str, company_name: str, email: str | None, columns: list[D6Column],
                  source: SourceTable) -> bytes:
    """Up to four months per D6 sheet (the form's four columns); more months → more sheets."""
    workbook = load_workbook(TEMPLATES_DIR / D6_TEMPLATE)
    template = workbook.active
    groups = [columns[i:i + len(D6Cells.COLUMN_STARTS)] for i in range(0, len(columns), len(D6Cells.COLUMN_STARTS))]
    for number, group in enumerate(groups or [[]], start=1):
        sheet = workbook.copy_worksheet(template)
        sheet.title = 'D6' if len(groups) <= 1 else f'D6 ({number})'
        _boxes(sheet, D6Cells.COMPANY_CODE, company_code, font=SMALL_VALUE_FONT)
        _put(sheet, D6Cells.NAME, company_name, LEFT, font=SMALL_VALUE_FONT)
        if email:
            _put(sheet, D6Cells.EMAIL, email, LEFT, font=SMALL_VALUE_FONT)
        for start, column in zip(D6Cells.COLUMN_STARTS, group):
            _d6_column(sheet, start, column)
    workbook.remove(template)
    return _with_source(workbook, source)


def _d6_column(sheet: Worksheet, start: str, column: D6Column) -> None:
    first = _column_index(start)
    letter = get_column_letter
    offset, row, width = D6Cells.PAYMENT_TYPE
    payment_type = f'{letter(first + offset)}{row}'
    _merge(sheet, f'{payment_type}:{letter(first + offset + width - 1)}{row}')
    _put(sheet, payment_type, column.payment_type, CENTER, font=SMALL_VALUE_FONT)
    _boxes(sheet, (start, D6Cells.PERIOD_ROW, 2), f'{column.month:%m}', font=SMALL_VALUE_FONT)
    _boxes(sheet, (letter(first + 2), D6Cells.PERIOD_ROW, 4), f'{column.month:%Y}', font=SMALL_VALUE_FONT)
    for row, value in ((D6Cells.PENSION_ROW, column.pension), (D6Cells.UPF_ROW, column.upf),
                       (D6Cells.HEALTH_ROW, column.health)):
        # The amount box is 9 narrow cells merged per column; merge it into one box for the whole number.
        box = f'{start}{row}:{letter(first + D6Cells.WIDTH - 1)}{row + 1}'
        _merge(sheet, box)
        _put(sheet, f'{start}{row}', _money(value), RIGHT, font=SMALL_VALUE_FONT)
    _boxes(sheet, (start, D6Cells.PAYMENT_DATE_ROW, 8), f'{column.payment_date:%d%m%Y}', font=SMALL_VALUE_FONT)


def _with_source(workbook: Workbook, source: SourceTable) -> bytes:
    xlsx_table_write(sheet=workbook.create_sheet(), sheet_title=source.sheet_title, columns=source.columns,
                     rows=source.rows)
    workbook.active = 0
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _boxes(sheet: Worksheet, where: tuple[str, int, int], text: str, *, font: Font = VALUE_FONT) -> None:
    """One character per box, from the first box; text longer than the boxes is a bug, not a silent cut."""
    start, row, count = where
    if len(text) > count:
        raise ValueError(f'"{text}" does not fit in {count} boxes at {start}{row}')
    first = _column_index(start)
    for offset, char in enumerate(text):
        _put(sheet, f'{get_column_letter(first + offset)}{row}', char, CENTER, font=font)


def _amount(sheet: Worksheet, where: tuple[int, str, str], value: Decimal) -> None:
    """Whole euros in the box before the printed dot, cents in the box after it."""
    row, whole_column, cents_column = where
    whole, cents = _money(value).split('.')
    _put(sheet, f'{whole_column}{row}', whole, RIGHT)
    _put(sheet, f'{cents_column}{row}', cents, LEFT)


def _put(sheet: Worksheet, coordinate: str, value: str, alignment: Alignment, *, font: Font = VALUE_FONT) -> None:
    cell = sheet[coordinate]
    cell.value = value          # text, so Excel keeps leading zeros (ЕГН, month) and never reformats
    cell.number_format = '@'
    cell.alignment = alignment
    cell.font = font


def _merge(sheet: Worksheet, box: str) -> None:
    target = CellRange(box)
    for merged in list(sheet.merged_cells.ranges):
        if not merged.isdisjoint(target):
            sheet.unmerge_cells(str(merged))
    sheet.merge_cells(box)


def _money(value: Decimal) -> str:
    return f'{value.quantize(Decimal("0.01")):.2f}'


def _column_index(letter: str) -> int:
    return column_index_from_string(letter)


def _unique_title(title: str, taken: set[str]) -> str:
    title = title[:31]
    candidate, n = title, 2
    while candidate in taken:
        suffix = f' ({n})'
        candidate, n = title[:31 - len(suffix)] + suffix, n + 1
    taken.add(candidate)
    return candidate
