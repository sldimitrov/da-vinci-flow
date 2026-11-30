import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from participants.domain.installments import (
    add_months,
    is_equal_split,
    months_spanned,
    propose_monthly_schedule,
    split_equally,
)

D = Decimal


class InstallmentProposalTests(SimpleTestCase):
    def test_one_installment_per_course_month(self):
        self.assertEqual(months_spanned(datetime.date(2026, 11, 2), datetime.date(2027, 2, 26)), 4)
        self.assertEqual(months_spanned(datetime.date(2026, 11, 2), datetime.date(2026, 11, 30)), 1)

    def test_amounts_always_add_up_and_the_last_takes_the_rounding(self):
        self.assertEqual(split_equally(D('316.00'), 4), [D('79.00')] * 4)
        self.assertEqual(split_equally(D('316.00'), 3), [D('105.33'), D('105.33'), D('105.34')])
        self.assertEqual(sum(split_equally(D('100.00'), 7)), D('100.00'))

    def test_due_dates_are_monthly_from_the_course_start(self):
        schedule = propose_monthly_schedule(D('316.00'), datetime.date(2026, 11, 2), datetime.date(2027, 2, 26))

        self.assertEqual([p.due_date for p in schedule], [
            datetime.date(2026, 11, 2), datetime.date(2026, 12, 2), datetime.date(2027, 1, 2), datetime.date(2027, 2, 2),
        ])
        self.assertEqual([p.sequence_no for p in schedule], [1, 2, 3, 4])

    def test_month_end_is_clamped(self):
        self.assertEqual(add_months(datetime.date(2027, 1, 31), 1), datetime.date(2027, 2, 28))
        self.assertEqual(add_months(datetime.date(2028, 1, 31), 1), datetime.date(2028, 2, 29))

    def test_equal_split_detection(self):
        self.assertTrue(is_equal_split([D('105.33'), D('105.33'), D('105.34')]))
        self.assertFalse(is_equal_split([D('150.00'), D('166.00')]))
