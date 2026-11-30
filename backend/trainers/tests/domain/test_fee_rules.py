from decimal import Decimal

from django.test import SimpleTestCase

from participants.domain.payments import AllocationRow, received_total
from trainers.domain.fee_rules import override_errors, suggested_gross

D = Decimal


class SuggestedGrossTests(SimpleTestCase):
    """The checks agreed in UC-B7."""

    def test_one_trainer_gets_half_of_the_received_money(self):
        self.assertEqual(suggested_gross(revenue_received=D('1000'), fee_percent=D('50'), share_percent=D('100')),
                         D('500.00'))

    def test_two_trainers_split_by_share(self):
        shares = [suggested_gross(revenue_received=D('1000'), fee_percent=D('50'), share_percent=D(share))
                  for share in ('70', '30')]
        self.assertEqual(shares, [D('350.00'), D('150.00')])

    def test_rounded_half_up_to_the_cent(self):
        self.assertEqual(suggested_gross(revenue_received=D('100.01'), fee_percent=D('50'), share_percent=D('100')),
                         D('50.01'))  # 50.005 → 50.01

    def test_no_money_received_means_no_fee(self):
        self.assertEqual(suggested_gross(revenue_received=D('0'), fee_percent=D('50'), share_percent=D('100')),
                         D('0.00'))


class OverrideTests(SimpleTestCase):
    def test_an_override_needs_a_reason(self):
        self.assertEqual(override_errors(gross_override=None, override_reason=None), [])
        self.assertEqual(override_errors(gross_override=D('600'), override_reason=' '), ['OVERRIDE_REASON_REQUIRED'])
        self.assertEqual(override_errors(gross_override=D('600'), override_reason='Допълнителни часове'), [])
        self.assertEqual(override_errors(gross_override=D('-1'), override_reason='x'), ['GROSS_NEGATIVE'])


class ReceivedTotalTests(SimpleTestCase):
    def test_payments_minus_reversals(self):
        rows = [
            AllocationRow(1, 'i1', 'INSTALLMENT', D('300'), None),
            AllocationRow(2, 'i2', 'INSTALLMENT', D('200'), None),
            AllocationRow(3, None, 'REVERSAL', D('200'), None, reverses_id=2),
        ]
        self.assertEqual(received_total(rows), D('300'))
