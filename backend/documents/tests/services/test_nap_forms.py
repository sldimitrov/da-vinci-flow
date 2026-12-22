"""The official D1 / D6 forms filled in from form data (UC-B9): the right boxes, the template kept."""
import datetime
from decimal import Decimal
from io import BytesIO

from django.test import SimpleTestCase
from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string, get_column_letter

from documents.services.nap_forms import nap_d1_render, nap_d6_render
from documents.services.spreadsheet import Column
from trainers.domain.compliance_reports import D1Form, D6Column, SourceTable, Split

SOURCE = SourceTable(sheet_title='Данни', columns=[Column('Възлагане')], rows=[['TAS-2026-0001']])


def boxes(sheet, row, first, count):
    start = column_index_from_string(first)
    return ''.join(sheet[f'{get_column_letter(start + i)}{row}'].value or '' for i in range(count))


def d1_form(**changes):
    values = dict(sheet_title='TAS-2026-0001 12.2026', month=datetime.date(2026, 12, 1), personal_id='8105155003',
                  last_name='Белчева', initials='АМ', insurable_base=Decimal('1125.00'),
                  pension=Split(Decimal('92.48'), Decimal('74.03')), upf=Split(Decimal('31.50'), Decimal('24.75')),
                  health=Split(Decimal('54.00'), Decimal('36.00')))
    return D1Form(**{**values, **changes})


class NapD1RenderTests(SimpleTestCase):
    def test_fills_the_boxes_of_one_sheet_per_form(self):
        content = nap_d1_render(company_code='999000777', forms=[d1_form(), d1_form(sheet_title='TAS-2 12.2026')],
                                source=SOURCE)

        book = load_workbook(BytesIO(content))
        self.assertEqual(book.sheetnames, ['D1 TAS-2026-0001 12.2026', 'D1 TAS-2 12.2026', 'Данни'])
        sheet = book.worksheets[0]
        self.assertEqual(sheet['F3'].value, 'НАЦИОНАЛНА АГЕНЦИЯ ЗА ПРИХОДИТЕ')   # the official form itself
        self.assertEqual(boxes(sheet, 4, 'Z', 2), '12')                          # 2. Месец
        self.assertEqual(boxes(sheet, 4, 'AG', 4), '2026')                       # 3. Година
        self.assertEqual(boxes(sheet, 4, 'AR', 13), '999000777')                 # 4. Код на задълженото лице
        self.assertEqual(boxes(sheet, 8, 'U', 10), '8105155003')                 # 5. ЕГН
        self.assertEqual((sheet['AP8'].value, boxes(sheet, 12, 'D', 2)), ('БЕЛЧЕВА', 'АМ'))   # 6, 7
        self.assertEqual(boxes(sheet, 12, 'H', 2), '14')                         # 12. Вид осигурен
        self.assertEqual((sheet['Y22'].value, sheet['AB22'].value), ('1125', '00'))           # 21
        self.assertEqual((sheet['AH22'].value, sheet['AK22'].value), ('92', '48'))            # 22 осигурител
        self.assertEqual((sheet['AM22'].value, sheet['AP22'].value), ('74', '03'))            # 22 лице
        self.assertEqual((sheet['AU22'].value, sheet['AX22'].value), ('54', '00'))            # 22.1 осигуряващ
        self.assertEqual((sheet['AZ22'].value, sheet['BC22'].value), ('36', '00'))            # 22.1 лице
        self.assertEqual((sheet['AH34'].value, sheet['AM34'].value), ('31', '24'))            # 26
        self.assertEqual(sheet['U4'].value, '0')                                 # 1. Код корекция: original
        self.assertEqual(book['Данни']['A2'].value, 'TAS-2026-0001')

    def test_no_forms_gives_one_blank_form(self):
        book = load_workbook(BytesIO(nap_d1_render(company_code='999000777', forms=[], source=SOURCE)))
        self.assertEqual(book.sheetnames, ['D1', 'Данни'])
        self.assertIsNone(book['D1']['Y22'].value)


class NapD6RenderTests(SimpleTestCase):
    def test_a_column_per_month_and_a_new_sheet_after_four(self):
        months = [D6Column(month=datetime.date(2026, m, 1), pension=Decimal('166.51'), upf=Decimal('56.25'),
                           health=Decimal('90.00'), payment_date=datetime.date(2027, 3, 31))
                  for m in range(8, 13)]

        book = load_workbook(BytesIO(nap_d6_render(company_code='999000777', company_name='Демо ЕООД',
                                                   email='office@example.test', columns=months, source=SOURCE)))

        self.assertEqual(book.sheetnames, ['D6 (1)', 'D6 (2)', 'Данни'])
        sheet = book['D6 (1)']
        self.assertEqual(boxes(sheet, 5, 'AK', 13), '999000777')
        self.assertEqual((sheet['K8'].value, sheet['G10'].value), ('Демо ЕООД', 'office@example.test'))
        self.assertEqual(boxes(sheet, 14, 'N', 6), '082026')            # 9. first column: August
        self.assertEqual(boxes(sheet, 14, 'AO', 6), '112026')           # fourth column: November
        self.assertEqual([sheet[f'N{r}'].value for r in (16, 20, 24)], ['166.51', '56.25', '90.00'])  # 10, 12, 14
        self.assertIn('N16:V17', [str(r) for r in sheet.merged_cells.ranges])   # one box for the amount
        self.assertEqual((sheet['U13'].value, sheet['AD13'].value), ('4', '4'))   # 8. Вид плащане
        self.assertIn('U13:V13', [str(r) for r in sheet.merged_cells.ranges])
        self.assertEqual(boxes(sheet, 33, 'N', 8), '31032027')          # 18. Дата: end of the payment month
        self.assertEqual(boxes(sheet, 33, 'W', 8), '31032027')
        self.assertEqual(boxes(book['D6 (2)'], 14, 'N', 6), '122026')

    def test_no_months_gives_one_blank_form_with_the_company(self):
        book = load_workbook(BytesIO(nap_d6_render(company_code='999000777', company_name='Демо ЕООД', email=None,
                                                   columns=[], source=SOURCE)))
        self.assertEqual(book.sheetnames, ['D6', 'Данни'])
        self.assertEqual(book['D6']['K8'].value, 'Демо ЕООД')
        self.assertIsNone(book['D6']['N16'].value)
