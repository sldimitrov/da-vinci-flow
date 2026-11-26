"""The net fee engine against the public 2026 calculator and the spec 11 §21 fixtures."""
import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from legal.domain.parameters import Cohort, RuleSetRef, parameters_checksum, parameters_parse
from trainers.domain.net_fee import (
    Allocation,
    Applicability,
    MonthFacts,
    NetFeeBlocked,
    NetFeeInput,
    TaxReason,
    birth_cohort,
    last_month,
    net_fee_calculate,
)
from trainers.domain.net_fee_breakdown import net_fee_rows, net_fee_snapshot

D = Decimal
COMPONENTS = [
    {'code': 'DOO_PENSION', 'label': 'Фонд „Пенсии“', 'cohort': 'AFTER_1959',
     'person_rate': '0.0658', 'payer_rate': '0.0822'},
    {'code': 'DZPO_UPF', 'label': 'ДЗПО — УПФ', 'cohort': 'AFTER_1959', 'person_rate': '0.022', 'payer_rate': '0.028'},
    {'code': 'HEALTH', 'label': 'Здравно осигуряване', 'cohort': 'ANY', 'person_rate': '0.032', 'payer_rate': '0.048'},
]


def rules(code, max_income):
    parameters = parameters_parse({
        'recognized_expense_rate': '0.25', 'advance_tax_rate': '0.10', 'min_monthly_wage': '620.20',
        'max_monthly_insurable_income': max_income, 'rounding': 'HALF_UP_CENT', 'components': COMPONENTS,
    })
    return RuleSetRef(id=code, code=code, version_no=1, checksum=parameters_checksum(parameters),
                      parameters=parameters)


JAN, AUG = rules('BG-CIVIL-2026-01', '2111.64'), rules('BG-CIVIL-2026-08', '2300.00')


def rule_for(month):
    return AUG if month >= datetime.date(2026, 8, 1) else JAN


def calc(gross, months, *, self_insured=False, q4_request=False, cohort=Cohort.AFTER_1959,
         payment=datetime.date(2026, 6, 30), amounts=None):
    facts = tuple(MonthFacts(month=m, insured_elsewhere=ins, other_income=other, max_reached=reached)
                  for m, ins, other, reached in months)
    return net_fee_calculate(NetFeeInput(
        gross=D(gross), months=facts, self_insured=self_insured, q4_withholding_requested=q4_request,
        birth_cohort=cohort, payment_date=payment, rules_by_month={f.month: rule_for(f.month) for f in facts},
        tax_rules=rule_for(payment), month_amounts=amounts))


JUNE, SEPT = datetime.date(2026, 6, 1), datetime.date(2026, 9, 1)
INSURED = (True, D('1000.00'), False)       # insured elsewhere, 1 000 € other income, room under the max
NOT_INSURED = (False, None, None)


class CalculatorExampleTests(SimpleTestCase):
    """gotovdoc.bg 2026 civil-contract calculator, 1 000 €, insured elsewhere (screenshot 2026-11-03)."""

    def test_one_thousand_euro(self):
        result = calc('1000.00', [(JUNE, *INSURED)])

        self.assertEqual((result.recognized_expenses, result.after_expenses, result.insurable_base),
                         (D('250.00'), D('750.00'), D('750.00')))
        amounts = {c.code: (c.person_amount, c.payer_amount) for c in result.months[0].components}
        self.assertEqual(amounts, {'DOO_PENSION': (D('49.35'), D('61.65')), 'DZPO_UPF': (D('16.50'), D('21.00')),
                                   'HEALTH': (D('24.00'), D('36.00'))})
        self.assertEqual((result.tax_base, result.withheld_tax), (D('660.15'), D('66.02')))
        # The site shows 844.14: it rounds the tax (66.015) down while displaying 66.02. HALF_UP gives 844.13;
        # the accountant confirms the rounding in #14.
        self.assertEqual(result.net_amount, D('844.13'))
        self.assertEqual((result.employer_contributions, result.employer_total_cost), (D('118.65'), D('1118.65')))

    def test_the_rows_show_where_each_euro_goes(self):
        rows = net_fee_rows(net_fee_snapshot(calc('1000.00', [(JUNE, *INSURED)])))['totals']

        table = [(r['label'], r['rate_percent'], r['amount'], r['kind']) for r in rows]
        self.assertEqual(table, [
            ('Брутно възнаграждение', None, '1000.00', 'amount'),
            ('Нормативно признати разходи', '25', '250.00', 'deduction'),
            ('Доход след НПР', None, '750.00', 'subtotal'),
            ('Осигурителен доход', None, '750.00', 'subtotal'),
            ('Фонд „Пенсии“', '6.58', '49.35', 'deduction'),
            ('ДЗПО — УПФ', '2.2', '16.50', 'deduction'),
            ('Здравно осигуряване', '3.2', '24.00', 'deduction'),
            ('Данъчна основа', None, '660.15', 'subtotal'),
            ('Авансов данък', '10', '66.02', 'deduction'),
            ('Нето за изплащане', None, '844.13', 'total'),
            ('Фонд „Пенсии“ — за сметка на възложителя', '8.22', '61.65', 'payer'),
            ('ДЗПО — УПФ — за сметка на възложителя', '2.8', '21.00', 'payer'),
            ('Здравно осигуряване — за сметка на възложителя', '4.8', '36.00', 'payer'),
            ('Осигуровки за сметка на възложителя', '15.82', '118.65', 'payer'),
            ('Общ разход за възложителя', None, '1118.65', 'total'),
        ])


class SpecFixtureTests(SimpleTestCase):
    """Spec 11 §21, LR-2026-01…08 (09 — historical pins — is covered by the service tests)."""

    def test_lr_01_02_the_ceiling_follows_the_service_month(self):
        june = calc('3000.00', [(JUNE, True, D('0.00'), False)])
        september = calc('3000.00', [(SEPT, True, D('0.00'), False)], payment=datetime.date(2026, 9, 30))
        self.assertEqual((june.insurable_base, september.insurable_base), (D('2111.64'), D('2250.00')))
        self.assertTrue(june.months[0].capped)

    def test_lr_03_04_not_insured_elsewhere_from_the_minimum_wage_up(self):
        below = calc('800.00', [(JUNE, *NOT_INSURED)])     # 600 after expenses
        above = calc('900.00', [(JUNE, *NOT_INSURED)])     # 675 after expenses
        self.assertEqual((below.months[0].applicability, below.employee_contributions),
                         (Applicability.BELOW_MIN_WAGE, D('0.00')))
        self.assertEqual(below.withheld_tax, D('60.00'))   # tax still withheld
        self.assertEqual((above.months[0].applicability, above.insurable_base), (Applicability.REQUIRED, D('675.00')))

    def test_lr_05_self_insured(self):
        result = calc('1000.00', [(JUNE, *INSURED)], self_insured=True)
        self.assertEqual((result.employee_contributions, result.employer_contributions, result.withheld_tax),
                         (D('0.00'), D('0.00'), D('0.00')))
        self.assertEqual((result.tax_reason, result.net_amount), (TaxReason.SELF_INSURED_RECIPIENT, D('1000.00')))

    def test_lr_06_07_fourth_quarter(self):
        without = calc('1000.00', [(SEPT, *INSURED)], payment=datetime.date(2026, 10, 15))
        requested = calc('1000.00', [(SEPT, *INSURED)], payment=datetime.date(2026, 10, 15), q4_request=True)
        self.assertEqual((without.withheld_tax, without.tax_reason), (D('0.00'), TaxReason.Q4_NO_REQUEST))
        self.assertEqual(requested.withheld_tax, D('66.02'))

    def test_lr_08_other_income_at_the_maximum(self):
        at_max = calc('1000.00', [(JUNE, True, D('2111.64'), False)])
        declared = calc('1000.00', [(JUNE, True, None, True)])
        for result in (at_max, declared):
            self.assertEqual((result.insurable_base, result.months[0].applicability),
                             (D('0.00'), Applicability.MAX_REACHED))


class AllocationTests(SimpleTestCase):
    def test_the_whole_fee_goes_to_the_last_month(self):
        self.assertEqual(last_month(D('553.00'), 3), [D('0.00'), D('0.00'), D('553.00')])
        self.assertEqual(last_month(D('553.00'), 1), [D('553.00')])

    def test_the_month_split_changes_the_minimum_wage_check(self):
        months = [(datetime.date(2026, 3, 1), *NOT_INSURED), (datetime.date(2026, 4, 1), *NOT_INSURED)]
        result = calc('1600.00', months)   # all 1600 in April → 1200 after expenses: above 620.20
        self.assertEqual(result.allocation, Allocation.LAST_MONTH)
        self.assertEqual([m.amount for m in result.months], [D('0.00'), D('1600.00')])
        self.assertEqual([m.applicability for m in result.months],
                         [Applicability.NO_INCOME, Applicability.REQUIRED])
        self.assertEqual(result.insurable_base, D('1200.00'))
        note = net_fee_rows(net_fee_snapshot(result))['totals'][3]['note']   # "Осигурителен доход"
        self.assertIsNone(note)   # the empty month doesn't make it "different per month"

        # An empty month is "no income", not "maximum reached", even when insured elsewhere.
        insured = calc('1000.00', [(JUNE, *INSURED), (datetime.date(2026, 7, 1), *INSURED)])
        self.assertEqual(insured.months[0].applicability, Applicability.NO_INCOME)

        # Split equally by hand: 800 a month → 600 after expenses each, below the minimum wage.
        equal = calc('1600.00', months, amounts=(D('800.00'), D('800.00')))
        self.assertEqual(equal.employee_contributions, D('0.00'))

        manual = calc('1600.00', months, amounts=(D('1000.00'), D('600.00')))
        self.assertEqual(manual.allocation, Allocation.ACCOUNTANT_MANUAL)
        self.assertEqual([m.applicability for m in manual.months],
                         [Applicability.REQUIRED, Applicability.BELOW_MIN_WAGE])

    def test_manual_amounts_must_add_up(self):
        with self.assertRaises(NetFeeBlocked) as blocked:
            calc('1000.00', [(JUNE, *INSURED)], amounts=(D('900.00'),))
        self.assertEqual(blocked.exception.codes, ['ALLOCATION_SUM_MISMATCH'])


class BlockerTests(SimpleTestCase):
    def test_birth_date_and_cohort(self):
        self.assertEqual(birth_cohort(datetime.date(1959, 12, 31)), Cohort.BEFORE_1960)
        for cohort, code in ((None, 'BIRTH_DATE_MISSING'), (Cohort.BEFORE_1960, 'BIRTH_COHORT_UNSUPPORTED')):
            with self.subTest(code=code), self.assertRaises(NetFeeBlocked) as blocked:
                calc('1000.00', [(JUNE, *INSURED)], cohort=cohort)
            self.assertEqual(blocked.exception.codes, [code])
        # No contributions due → the birth date doesn't matter.
        self.assertEqual(calc('800.00', [(JUNE, *NOT_INSURED)], cohort=None).employee_contributions, D('0.00'))

    def test_unknown_other_income_and_missing_rules(self):
        with self.assertRaises(NetFeeBlocked) as blocked:
            calc('1000.00', [(JUNE, True, None, False)])
        self.assertEqual(blocked.exception.codes, ['OTHER_INCOME_UNKNOWN'])

        with self.assertRaises(NetFeeBlocked) as blocked:
            net_fee_calculate(NetFeeInput(
                gross=D('100'), months=(MonthFacts(JUNE, False, None, None),), self_insured=False,
                q4_withholding_requested=False, birth_cohort=Cohort.AFTER_1959, payment_date=JUNE,
                rules_by_month={JUNE: None}, tax_rules=None))
        self.assertEqual(blocked.exception.codes, ['LEGAL_RULE_NOT_FOUND'])
