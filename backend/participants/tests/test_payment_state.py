import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from participants.domain.payments import AllocationRow, InstallmentRow, close_blockers, payment_state

D = Decimal
TODAY = datetime.date(2026, 12, 15)
INSTALLMENTS = [
    InstallmentRow('i1', 1, datetime.date(2026, 11, 2), D('79.00')),
    InstallmentRow('i2', 2, datetime.date(2026, 12, 2), D('79.00')),
    InstallmentRow('i3', 3, datetime.date(2027, 1, 2), D('79.00')),
    InstallmentRow('i4', 4, datetime.date(2027, 2, 2), D('79.00')),
]


def paid(alloc_id, installment_id, on=datetime.date(2026, 11, 3)):
    return AllocationRow(alloc_id, installment_id, 'INSTALLMENT', D('79.00'), on)


class PaymentStateTests(SimpleTestCase):
    def test_nothing_paid_two_installments_overdue(self):
        state = payment_state(INSTALLMENTS, [], TODAY, D('316.00'))

        self.assertEqual([s.state for s in state.installments], ['OVERDUE', 'OVERDUE', 'DUE', 'DUE'])
        self.assertEqual((state.paid, state.outstanding, state.overdue, state.status),
                         (D('0.00'), D('316.00'), D('158.00'), 'UNPAID'))
        self.assertTrue(state.is_overdue)

    def test_paid_for_two_months_at_once(self):
        state = payment_state(INSTALLMENTS, [paid('a1', 'i1'), paid('a2', 'i2')], TODAY, D('316.00'))

        self.assertEqual([s.state for s in state.installments], ['PAID', 'PAID', 'DUE', 'DUE'])
        self.assertEqual((state.paid, state.outstanding, state.overdue, state.status),
                         (D('158.00'), D('158.00'), D('0.00'), 'PARTIAL'))
        self.assertEqual(state.installments[0].paid_on, datetime.date(2026, 11, 3))
        self.assertFalse(state.is_overdue)

    def test_reversed_payment_no_longer_counts(self):
        allocations = [paid('a1', 'i1'), AllocationRow('r1', 'i1', 'REVERSAL', D('79.00'), TODAY, reverses_id='a1')]

        state = payment_state(INSTALLMENTS, allocations, TODAY, D('316.00'))

        self.assertEqual(state.installments[0].state, 'OVERDUE')
        self.assertEqual(state.paid, D('0.00'))

    def test_due_today_is_not_overdue(self):
        state = payment_state(INSTALLMENTS, [], datetime.date(2026, 11, 2), D('316.00'))

        self.assertEqual(state.installments[0].state, 'DUE')

    def test_fully_paid_can_be_closed(self):
        allocations = [paid(f'a{n}', f'i{n}') for n in range(1, 5)]

        state = payment_state(INSTALLMENTS, allocations, TODAY, D('316.00'))

        self.assertEqual((state.status, state.outstanding), ('PAID', D('0.00')))
        self.assertEqual(close_blockers('ACTIVE', state), [])
        self.assertEqual(close_blockers('ACTIVE', payment_state(INSTALLMENTS, [], TODAY, D('316.00'))),
                         ['OUTSTANDING_BALANCE'])
