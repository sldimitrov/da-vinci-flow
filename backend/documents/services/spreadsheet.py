"""Write a table as an .xlsx file (list exports, decided 2026-10-29).

Callers pass display-ready rows: masked identifiers, labels instead of codes. Text that Excel would
read as a formula (starting with = + - @) is written as plain text, so a name or note typed into the
app can never run as a formula in someone's spreadsheet (CSV/formula injection).
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
FORMULA_STARTS = ('=', '+', '-', '@', '\t', '\r')
MAX_WIDTH = 50


@dataclass(frozen=True)
class Column:
    title: str
    number_format: str | None = None  # e.g. 'DD.MM.YYYY' or '#,##0.00'


def xlsx_render(*, sheet_title: str, columns: list[Column], rows: list[list]) -> bytes:
    workbook = Workbook()
    xlsx_table_write(sheet=workbook.active, sheet_title=sheet_title, columns=columns, rows=rows)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def xlsx_table_write(*, sheet: Worksheet, sheet_title: str, columns: list[Column], rows: list[list]) -> None:
    """Write a header row and the rows into an (empty) sheet, with formats, widths and a filter."""
    sheet.title = sheet_title[:31]  # Excel's limit
    sheet.append([column.title for column in columns])
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append([_safe(value) for value in row])

    for index, column in enumerate(columns, start=1):
        letter = get_column_letter(index)
        if column.number_format:
            for cell in sheet[letter][1:]:
                cell.number_format = column.number_format
        longest = max((len(str(cell.value)) for cell in sheet[letter] if cell.value is not None), default=0)
        sheet.column_dimensions[letter].width = min(longest + 2, MAX_WIDTH)
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = sheet.dimensions


def _safe(value):
    if isinstance(value, str) and value.startswith(FORMULA_STARTS):
        return "'" + value
    if isinstance(value, Decimal):
        return value  # openpyxl writes Decimal as a number
    if isinstance(value, (datetime.date, int, float)) or value is None:
        return value
    return str(value)
