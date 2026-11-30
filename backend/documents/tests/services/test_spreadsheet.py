import datetime
from decimal import Decimal
from io import BytesIO

from django.test import SimpleTestCase
from openpyxl import load_workbook

from documents.services.spreadsheet import Column, xlsx_render


def read(content):
    return load_workbook(BytesIO(content)).active


class XlsxRenderTests(SimpleTestCase):
    def test_header_rows_and_types(self):
        sheet = read(xlsx_render(sheet_title='Обучители', columns=[
            Column('Име'), Column('Дата', number_format='DD.MM.YYYY'), Column('Сума'), Column('Празно')],
            rows=[['Анна', datetime.date(2026, 10, 30), Decimal('12.50'), None]]))

        self.assertEqual(sheet.title, 'Обучители')
        self.assertEqual([c.value for c in sheet[1]], ['Име', 'Дата', 'Сума', 'Празно'])
        self.assertTrue(sheet['A1'].font.bold)
        self.assertEqual((sheet['A2'].value, sheet['B2'].value.date(), sheet['C2'].value, sheet['D2'].value),
                         ('Анна', datetime.date(2026, 10, 30), 12.5, None))
        self.assertEqual(sheet['B2'].number_format, 'DD.MM.YYYY')
        self.assertEqual(sheet.freeze_panes, 'A2')

    def test_text_that_looks_like_a_formula_stays_text(self):
        sheet = read(xlsx_render(sheet_title='x', columns=[Column('a')],
                                 rows=[['=HYPERLINK("http://example.test")'], ['+359 88'], ['@SUM(A1)']]))

        self.assertEqual([sheet[f'A{n}'].value for n in (2, 3, 4)],
                         ['\'=HYPERLINK("http://example.test")', "'+359 88", "'@SUM(A1)"])
        self.assertEqual({sheet[f'A{n}'].data_type for n in (2, 3, 4)}, {'s'})
