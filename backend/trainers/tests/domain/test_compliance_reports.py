"""D1 / D6 form data and the source rows from stored net snapshots (UC-B9). Pure: hand-written snapshots."""
import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from shared.domain.errors import DomainError
from trainers.domain.compliance_reports import ReportSource, Split, d1_forms, d6_columns, source_table

RULE = {'id': 1, 'code': 'BG-CIVIL-2026-08', 'version_no': 1, 'checksum': 'x'}
PENSION = ('DOO_PENSION', 'Фонд „Пенсии“', '10.00', '20.00')
UPF = ('DZPO_UPF', 'ДЗПО — УПФ', '1.00', '2.00')
HEALTH = ('HEALTH', 'Здравно осигуряване', '3.00', '5.00')


def month(day, amount, *, components=(), applicability='REQUIRED', capped=False, base=None):
    return {'month': day, 'amount': amount, 'expense_rate': '0.25', 'expenses': '0.00', 'after_expenses': amount,
            'applicability': applicability, 'insurable_base': base or amount, 'capped': capped, 'rule': RULE,
            'components': [{'code': code, 'label': label, 'person_rate': '0.1', 'payer_rate': '0.1',
                            'person_amount': person, 'payer_amount': payer}
                           for code, label, person, payer in components]}


def source(code, first, last, months, *, middle=None, signed=False, paid=datetime.date(2027, 3, 16)):
    return ReportSource(assignment_code=code, course_name='Курс', trainer_first_name=first,
                        trainer_middle_name=middle, trainer_last_name=last, personal_id_type='EGN',
                        personal_id='0000000000', contract_signed=signed, calculation_version=1,
                        payment_date=paid, net_snapshot={'months': months})


class D1FormTests(SimpleTestCase):
    def test_one_form_per_person_and_month_with_income(self):
        forms = d1_forms([
            source('TAS-2', 'Борис', 'Колев', [month('2026-11-01', '0.00', applicability='NO_INCOME'),
                                               month('2026-12-01', '1500.00', components=[PENSION, UPF, HEALTH],
                                                     base='1125.00')]),
            source('TAS-1', 'Анна', 'Белчева', [month('2026-12-01', '500.00')], middle='Мария'),
        ])

        self.assertEqual([f.sheet_title for f in forms], ['TAS-1 12.2026', 'TAS-2 12.2026'])   # by surname
        anna, boris = forms
        self.assertEqual((anna.last_name, anna.initials, anna.personal_id), ('Белчева', 'АМ', '0000000000'))
        self.assertEqual(anna.pension, Split())          # below the minimum wage: zeros, still a form
        self.assertEqual(boris.month, datetime.date(2026, 12, 1))
        self.assertEqual(boris.insurable_base, Decimal('1125.00'))
        self.assertEqual((boris.pension, boris.upf, boris.health),
                         (Split(Decimal('20.00'), Decimal('10.00')), Split(Decimal('2.00'), Decimal('1.00')),
                          Split(Decimal('5.00'), Decimal('3.00'))))

    def test_a_component_without_a_box_on_the_form_stops_the_export(self):
        unknown = ('NEW_FUND', 'Нов фонд', '1.00', '1.00')
        with self.assertRaises(DomainError) as error:
            d1_forms([source('TAS-1', 'Анна', 'Белчева', [month('2026-12-01', '1500.00', components=[unknown])])])
        self.assertEqual(error.exception.code, 'COMPLIANCE_COMPONENT_UNMAPPED')


class D6ColumnTests(SimpleTestCase):
    def test_sums_each_fund_per_service_month(self):
        columns = d6_columns([
            source('TAS-1', 'Анна', 'Белчева', [month('2026-11-01', '1000.00', components=[PENSION, HEALTH]),
                                                month('2026-12-01', '1000.00', components=[PENSION])]),
            source('TAS-2', 'Борис', 'Колев', [month('2026-11-01', '1000.00', components=[HEALTH, UPF])],
                   paid=datetime.date(2027, 3, 20)),
        ])

        self.assertEqual([c.month for c in columns], [datetime.date(2026, 11, 1), datetime.date(2026, 12, 1)])
        november, december = columns
        self.assertEqual((november.pension, november.upf, november.health),
                         (Decimal('30.00'), Decimal('3.00'), Decimal('16.00')))
        self.assertIsNone(november.payment_date)          # two different payment days
        self.assertEqual(december.payment_date, datetime.date(2027, 3, 16))

    def test_no_sources_no_columns(self):
        self.assertEqual(d6_columns([]), [])


class SourceTableTests(SimpleTestCase):
    def test_a_row_per_month_with_income_and_a_column_per_fund(self):
        table = source_table([source('TAS-1', 'Анна', 'Белчева', [
            month('2026-11-01', '0.00', applicability='NO_INCOME'),
            month('2026-12-01', '2000.00', components=[HEALTH], capped=True),
        ], signed=True)])

        titles = [c.title for c in table.columns]
        self.assertIn('Здравно осигуряване — възложител', titles)
        self.assertEqual(len(table.rows), 1)
        row = dict(zip(titles, table.rows[0]))
        self.assertEqual((row['Обучител'], row['ЕГН / ЛНЧ']), ('Анна Белчева', '0000000000'))
        self.assertEqual(row['Месец на услугата'], datetime.date(2026, 12, 1))
        self.assertEqual(row['Основание'], 'Осигурява се (до максимума)')
        self.assertEqual((row['Осигуровки — лице'], row['Осигуровки — възложител']), (Decimal('3.00'), Decimal('5.00')))
        self.assertEqual((row['Договорът е подписан'], row['Правни правила']), ('Да', 'BG-CIVIL-2026-08 v1'))
