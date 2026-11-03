"""The fee calculation after the course (UC-B7, ADR-0002)."""
import datetime
from decimal import Decimal

from django.test import TestCase

from audit.models import AuditEvent
from core.services.company import company_update
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.services.payments import confirm_payments, reverse_payment
from participants.tests.helpers import make_open_course, make_participant
from shared.domain.errors import DomainError
from trainers.services.assignments import assignment_fee_share_update
from trainers.services.calculations import calculation_approve, calculation_create
from trainers.tests.helpers import make_accepted, make_accountant, make_admin

D = Decimal


def pay(user, course, amount):
    """A participant who paid `amount` for the course in one payment; returns the payment."""
    enrollment = create_enrollment(user=user, course_id=course.id, participant_id=make_participant(user).id)
    set_price(user=user, enrollment_id=enrollment.id, list_price=amount)
    set_payment_plan(user=user, enrollment_id=enrollment.id, option='ONE_TIME')
    activate(user=user, enrollment_id=enrollment.id)
    confirm_payments(user=user, enrollment_id=enrollment.id, sequence_numbers=[1],
                     received_on=datetime.date(2026, 10, 1))
    return enrollment.allocations.get()


class CalculationTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.accountant = make_accountant(self.admin.company)
        self.course = make_open_course(self.admin)

    def calculate(self, assignment, **values):
        return calculation_create(user=self.accountant, assignment_id=assignment.id, **values)

    def test_half_of_the_money_received_for_one_trainer(self):
        pay(self.admin, self.course, D('600'))
        pay(self.admin, self.course, D('400'))
        assignment = make_accepted(self.admin, course=self.course)

        calculation = self.calculate(assignment)

        self.assertEqual((calculation.version_no, calculation.status), (1, 'DRAFT'))
        self.assertEqual((calculation.revenue_received, calculation.fee_percent, calculation.share_percent),
                         (D('1000'), D('50'), D('100')))
        self.assertEqual((calculation.suggested_gross, calculation.gross_amount), (D('500.00'), D('500.00')))
        self.assertEqual(calculation.details_snapshot['net'], 'PENDING_LEGAL_RULES')

    def test_reversed_payments_do_not_count_and_the_company_percent_is_used(self):
        pay(self.admin, self.course, D('600'))
        reverse_payment(user=self.admin, allocation_id=pay(self.admin, self.course, D('400')).id, reason='Грешка')
        company_update(user=self.admin, data={'trainer_fee_percent': D('40')})
        assignment = make_accepted(self.admin, course=self.course)

        calculation = self.calculate(assignment)

        self.assertEqual((calculation.revenue_received, calculation.gross_amount), (D('600'), D('240.00')))

    def test_two_trainers_split_by_share_and_shares_must_add_up(self):
        pay(self.admin, self.course, D('1000'))
        first = make_accepted(self.admin, course=self.course)
        assignment_fee_share_update(user=self.admin, assignment_id=first.id, fee_share_percent=D('70'))
        second = make_accepted(self.admin, course=self.course)

        with self.assertRaises(DomainError) as error:  # 70 + 100
            self.calculate(first)
        self.assertEqual(error.exception.code, 'FEE_SHARES_NOT_100')

        assignment_fee_share_update(user=self.admin, assignment_id=second.id, fee_share_percent=D('30'))
        self.assertEqual([self.calculate(a).gross_amount for a in (first, second)], [D('350.00'), D('150.00')])

    def test_an_override_needs_a_reason_and_is_audited(self):
        assignment = make_accepted(self.admin, course=self.course)
        with self.assertRaises(DomainError) as error:
            self.calculate(assignment, gross_override=D('300'))
        self.assertEqual(error.exception.code, 'OVERRIDE_REASON_REQUIRED')

        calculation = self.calculate(assignment, gross_override=D('300'), override_reason='Допълнителни часове')

        self.assertEqual((calculation.suggested_gross, calculation.gross_amount), (D('0.00'), D('300')))
        event = AuditEvent.objects.get(action='CALCULATION_CREATED')
        self.assertEqual(event.metadata_json['override_reason'], 'Допълнителни часове')

    def test_blocked_until_the_declaration_is_confirmed(self):
        assignment = make_accepted(self.admin, course=self.course, declaration=False)

        with self.assertRaises(DomainError) as error:
            self.calculate(assignment)
        self.assertEqual(error.exception.code, 'DECLARATION_NOT_CONFIRMED')

    def test_recalculating_voids_the_old_draft(self):
        assignment = make_accepted(self.admin, course=self.course)
        first = self.calculate(assignment)
        pay(self.admin, self.course, D('200'))

        second = self.calculate(assignment)

        first.refresh_from_db()
        self.assertEqual((first.status, second.version_no, second.gross_amount), ('VOID', 2, D('100.00')))

    def test_approve_locks_it_and_later_payments_change_nothing(self):
        pay(self.admin, self.course, D('1000'))
        assignment = make_accepted(self.admin, course=self.course)
        calculation = self.calculate(assignment)

        approved = calculation_approve(user=self.accountant, calculation_id=calculation.id)
        pay(self.admin, self.course, D('500'))

        approved.refresh_from_db()
        assignment.refresh_from_db()
        self.assertEqual((approved.status, approved.gross_amount, assignment.status),
                         ('APPROVED', D('500.00'), 'CALCULATED'))
        self.assertIsNotNone(approved.locked_at)
        with self.assertRaises(DomainError):
            self.calculate(assignment)

    def test_a_draft_made_with_an_old_share_cannot_be_approved(self):
        assignment = make_accepted(self.admin, course=self.course)
        calculation = self.calculate(assignment)
        # A second trainer joins: 50% + 50%, so the shares add up again, but the draft still says 100%.
        assignment_fee_share_update(user=self.admin, assignment_id=assignment.id, fee_share_percent=D('50'))
        make_accepted(self.admin, course=self.course, fee_share_percent=D('50'))

        with self.assertRaises(DomainError) as error:
            calculation_approve(user=self.accountant, calculation_id=calculation.id)
        self.assertEqual((error.exception.code, error.exception.details['changed']),
                         ('CALCULATION_STALE', ['share_percent']))
