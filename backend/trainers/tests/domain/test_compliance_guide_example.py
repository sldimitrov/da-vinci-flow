"""The accountant's D1 / D6 guide (2026-11-17), end to end through the engine: 2 courses, 2 trainers on civil
contracts, 100 € gross each, work and payment in September 2026. Acceptance table §15 (D1, D6 and the tax
each trainer has withheld; чл. 55 / чл. 73 themselves are not built yet).

Scenarios: А — not insured elsewhere, under the minimum wage, no contributions; Б — insured elsewhere under
the maximum, born after 1959 (УПФ); СОЛ — self-insured with a written declaration.
"""
import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from trainers.domain.compliance_reports import ReportSource, d1_forms, d6_columns, d6_matches_d1_check
from trainers.domain.net_fee_breakdown import net_fee_snapshot
from trainers.tests.domain.test_net_fee import calc

D = Decimal
SEPT = datetime.date(2026, 9, 1)
PAID_ON = datetime.date(2026, 9, 25)
SCENARIOS = {
    'А': {'months': [(SEPT, False, None, None)]},
    'Б': {'months': [(SEPT, True, D('1000.00'), False)]},
    'СОЛ': {'months': [(SEPT, False, None, None)], 'self_insured': True},
}


def trainer(name, scenario):
    options = SCENARIOS[scenario]
    result = calc('100.00', options['months'], self_insured=options.get('self_insured', False), payment=PAID_ON)
    source = ReportSource(trainer_id=name, assignment_code=f'TAS-{name}', course_name=f'Курс {name}',
                          trainer_first_name=name, trainer_middle_name=None, trainer_last_name=name,
                          personal_id_type='EGN', personal_id='0000000000', contract_signed=True,
                          calculation_version=1, payment_date=PAID_ON, net_snapshot=net_fee_snapshot(result))
    return source, result


def run(*scenarios):
    trainers = [trainer(f'Обучител{i}', s) for i, s in enumerate(scenarios, start=1)]
    sources = [s for s, _ in trainers]
    forms, columns = d1_forms(sources), d6_columns(sources, payment_month=SEPT)
    d6_matches_d1_check(forms, columns)
    return forms, columns, sum((r.withheld_tax for _, r in trainers), D('0.00'))


class GuideExampleTests(SimpleTestCase):
    def test_scenario_b_one_trainer(self):
        _, result = trainer('Иван', 'Б')
        self.assertEqual((result.insurable_base, result.employee_contributions, result.employer_contributions),
                         (D('75.00'), D('8.99'), D('11.87')))
        self.assertEqual((result.tax_base, result.withheld_tax, result.net_amount), (D('66.01'), D('6.60'), D('84.41')))

    def test_b_and_b(self):
        forms, columns, tax = run('Б', 'Б')

        self.assertEqual(len(forms), 2)
        self.assertEqual({(f.month, f.insured_type, f.insurable_base) for f in forms}, {(SEPT, '14', D('75.00'))})
        (column,) = columns
        self.assertEqual((column.month, column.payment_type, column.payment_date),
                         (SEPT, '4', datetime.date(2026, 9, 30)))
        self.assertEqual((column.pension, column.upf, column.health, column.total),
                         (D('22.22'), D('7.50'), D('12.00'), D('41.72')))
        self.assertEqual(tax, D('13.20'))

    def test_a_and_a(self):
        forms, columns, tax = run('А', 'А')
        self.assertEqual((forms, columns, tax), ([], [], D('15.00')))

    def test_self_insured_and_self_insured(self):
        forms, columns, tax = run('СОЛ', 'СОЛ')
        self.assertEqual((forms, columns, tax), ([], [], D('0.00')))

    def test_a_and_self_insured(self):
        forms, columns, tax = run('А', 'СОЛ')
        self.assertEqual((forms, columns, tax), ([], [], D('7.50')))

    def test_b_and_a(self):
        forms, columns, tax = run('Б', 'А')
        self.assertEqual(len(forms), 1)
        self.assertEqual(columns[0].total, D('20.86'))
        self.assertEqual(tax, D('14.10'))

    def test_work_in_two_months_paid_at_once(self):
        """§13: 400 € for October (160) and November (240), paid 10.12.2026 → D1 and D6 per work month."""
        months = [(datetime.date(2026, 10, 1), True, D('1000.00'), False),
                  (datetime.date(2026, 11, 1), True, D('1000.00'), False)]
        result = calc('400.00', months, payment=datetime.date(2026, 12, 10), amounts=(D('160.00'), D('240.00')))
        source = ReportSource(trainer_id='Иван', assignment_code='TAS-1', course_name='Курс', trainer_first_name='Иван',
                              trainer_middle_name=None, trainer_last_name='Иванов', personal_id_type='EGN',
                              personal_id='0000000000', contract_signed=True, calculation_version=1,
                              payment_date=datetime.date(2026, 12, 10), net_snapshot=net_fee_snapshot(result))

        forms = d1_forms([source])
        columns = d6_columns([source], payment_month=datetime.date(2026, 12, 1))
        d6_matches_d1_check(forms, columns)
        self.assertEqual([(f.month.month, f.insurable_base) for f in forms], [(10, D('120.00')), (11, D('180.00'))])
        self.assertEqual([(c.month.month, c.payment_date) for c in columns],
                         [(10, datetime.date(2026, 12, 31)), (11, datetime.date(2026, 12, 31))])
        self.assertEqual(result.withheld_tax, D('0.00'))    # Q4 without a written request
