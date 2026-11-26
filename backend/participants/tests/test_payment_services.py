import datetime
from decimal import Decimal
from unittest import mock

from django.test import TestCase

from audit.models import AuditEvent
from participants.models import PaymentAllocation
from participants.selectors.enrollments import get_payments
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.services.payments import close_enrollment, confirm_payments, reverse_payment
from participants.tests.helpers import make_admin, make_open_course, make_participant
from shared.domain.errors import DomainError

D = Decimal
TODAY = datetime.date(2026, 12, 15)


def active_enrollment(user, price='316.00', option='INSTALLMENTS'):
    course = make_open_course(user, start_date=datetime.date(2026, 11, 2), end_date=datetime.date(2027, 2, 26))
    enrollment = create_enrollment(user=user, course_id=course.id, participant_id=make_participant(user).id)
    set_price(user=user, enrollment_id=enrollment.id, list_price=D(price))
    set_payment_plan(user=user, enrollment_id=enrollment.id, option=option)
    return activate(user=user, enrollment_id=enrollment.id)


@mock.patch('participants.services.payments.business_today', return_value=TODAY)
@mock.patch('participants.selectors.enrollments.business_today', return_value=TODAY)
class PaymentFlowTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.enrollment = active_enrollment(self.user)

    def test_confirm_several_months_at_once(self, *_):
        confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1, 2],
                         received_on=datetime.date(2026, 12, 10))

        payments = get_payments(self.enrollment)
        self.assertEqual((payments.paid, payments.outstanding, payments.status), (D('158.00'), D('158.00'), 'PARTIAL'))
        event = AuditEvent.objects.get(action='ENROLLMENT_PAYMENT_CONFIRMED')
        self.assertEqual(event.after_json, {'installments': [1, 2], 'amount': '158.00', 'received_on': '2026-12-10'})

    def test_overdue_before_payment(self, *_):
        payments = get_payments(self.enrollment)

        self.assertEqual((payments.overdue, [s.state for s in payments.installments]),
                         (D('158.00'), ['OVERDUE', 'OVERDUE', 'DUE', 'DUE']))

    def test_cannot_pay_twice_or_unknown_or_in_the_future(self, *_):
        confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1])

        for numbers, received_on, code in [([1], None, 'INSTALLMENT_ALREADY_PAID'),
                                           ([9], None, 'UNKNOWN_INSTALLMENT'),
                                           ([2], TODAY + datetime.timedelta(days=1), 'RECEIVED_IN_FUTURE')]:
            with self.subTest(code=code), self.assertRaises(DomainError) as error:
                confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=numbers,
                                 received_on=received_on)
            self.assertEqual(error.exception.code, code)

    def test_reverse_keeps_history_and_reopens_the_installment(self, *_):
        confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1])
        payment = PaymentAllocation.objects.get(kind='INSTALLMENT')

        reverse_payment(user=self.user, allocation_id=payment.id, reason='Wrong participant')

        self.assertEqual(PaymentAllocation.objects.count(), 2)  # nothing deleted
        self.assertEqual(get_payments(self.enrollment).installments[0].state, 'OVERDUE')
        with self.assertRaises(DomainError) as error:
            reverse_payment(user=self.user, allocation_id=payment.id, reason='again')
        self.assertEqual(error.exception.code, 'ALREADY_REVERSED')
        # The installment can be confirmed again afterwards.
        confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1])
        self.assertEqual(get_payments(self.enrollment).installments[0].state, 'PAID')

    def test_reverse_needs_a_reason(self, *_):
        confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1])
        payment = PaymentAllocation.objects.get()

        with self.assertRaises(DomainError) as error:
            reverse_payment(user=self.user, allocation_id=payment.id, reason='  ')
        self.assertEqual(error.exception.code, 'REASON_REQUIRED')

    def test_close_only_when_everything_is_paid(self, *_):
        with self.assertRaises(DomainError) as error:
            close_enrollment(user=self.user, enrollment_id=self.enrollment.id)
        self.assertEqual(error.exception.details['blockers'], ['OUTSTANDING_BALANCE'])

        confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1, 2, 3, 4])
        closed = close_enrollment(user=self.user, enrollment_id=self.enrollment.id)

        self.assertEqual(closed.status, 'CLOSED')
        event = AuditEvent.objects.get(action='ENROLLMENT_CLOSED')
        self.assertEqual((event.after_json['paid'], event.after_json['outstanding']), ('316.00', '0.00'))
        # A closed enrollment takes no more payments or reversals.
        with self.assertRaises(DomainError):
            confirm_payments(user=self.user, enrollment_id=self.enrollment.id, sequence_numbers=[1])

    def test_one_time_payment(self, *_):
        enrollment = active_enrollment(self.user, price='299.00', option='ONE_TIME')

        confirm_payments(user=self.user, enrollment_id=enrollment.id, sequence_numbers=[1])

        self.assertEqual(get_payments(enrollment).status, 'PAID')


class DraftEnrollmentTests(TestCase):
    def test_payments_need_an_active_enrollment(self):
        user = make_admin()
        course = make_open_course(user)
        enrollment = create_enrollment(user=user, course_id=course.id, participant_id=make_participant(user).id)

        with self.assertRaises(DomainError) as error:
            confirm_payments(user=user, enrollment_id=enrollment.id, sequence_numbers=[1])
        self.assertEqual(error.exception.code, 'ENROLLMENT_NOT_ACTIVE')
