"""Paid and reported, marked by hand (ADR-0004): CONTRACTED → PAID → REPORTED, undo with a reason."""
import datetime

from django.test import TestCase
from django.utils import timezone

from audit.models import AuditEvent
from shared.domain.errors import DomainError
from trainers.domain.choices import AssignmentStatus
from trainers.selectors.compliance_export import compliance_report_sources
from trainers.services.assignments import (
    assignment_mark_paid,
    assignment_mark_reported,
    assignment_payment_undo,
    contract_sign,
)
from trainers.services.compliance import compliance_month_mark_reported
from trainers.tests.helpers import make_accountant, make_admin, make_contract_ready


def make_contracted(user):
    assignment, contract = make_contract_ready(user)
    contract_sign(user=make_accountant(user.company), contract_id=contract.id)
    assignment.refresh_from_db()
    return assignment


class AssignmentPayoutTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.assignment = make_contracted(self.user)
        self.today = timezone.localdate()

    def test_mark_paid_stores_the_date_and_audits(self):
        paid = assignment_mark_paid(user=self.user, assignment_id=self.assignment.id, paid_on=self.today)

        self.assertEqual((paid.status, paid.paid_on), (AssignmentStatus.PAID, self.today))
        event = AuditEvent.objects.get(action='ASSIGNMENT_PAID')
        self.assertEqual((event.before_json, event.after_json), ({'status': 'CONTRACTED'}, {'status': 'PAID'}))

    def test_payment_date_cannot_be_in_the_future(self):
        with self.assertRaises(DomainError) as raised:
            assignment_mark_paid(user=self.user, assignment_id=self.assignment.id,
                                 paid_on=self.today + datetime.timedelta(days=1))

        self.assertEqual(raised.exception.code, 'PAID_ON_IN_FUTURE')

    def test_only_a_contracted_assignment_can_be_marked_paid(self):
        assignment_mark_paid(user=self.user, assignment_id=self.assignment.id, paid_on=self.today)

        with self.assertRaises(DomainError) as raised:
            assignment_mark_paid(user=self.user, assignment_id=self.assignment.id, paid_on=self.today)
        self.assertEqual(raised.exception.code, 'INVALID_STATE')

    def test_undo_needs_a_reason_and_clears_the_date(self):
        assignment_mark_paid(user=self.user, assignment_id=self.assignment.id, paid_on=self.today)
        with self.assertRaises(DomainError):
            assignment_payment_undo(user=self.user, assignment_id=self.assignment.id, reason='  ')

        undone = assignment_payment_undo(user=self.user, assignment_id=self.assignment.id, reason='Грешно отбелязано')

        self.assertEqual((undone.status, undone.paid_on), (AssignmentStatus.CONTRACTED, None))
        event = AuditEvent.objects.filter(action='ASSIGNMENT_CONTRACTED').latest('occurred_at')
        self.assertEqual(event.metadata_json, {'reason': 'Грешно отбелязано'})

    def test_mark_reported(self):
        assignment_mark_paid(user=self.user, assignment_id=self.assignment.id, paid_on=self.today)

        reported = assignment_mark_reported(user=self.user, assignment_id=self.assignment.id)

        self.assertEqual(reported.status, AssignmentStatus.REPORTED)
        self.assertIsNotNone(reported.reported_at)
        with self.assertRaises(DomainError):
            assignment_payment_undo(user=self.user, assignment_id=self.assignment.id, reason='късно')


class ComplianceMonthTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.today = timezone.localdate()
        self.month = self.today.replace(day=1)

    def test_paid_fee_goes_by_the_actual_payment_date(self):
        assignment = make_contracted(self.user)
        planned = assignment.calculations.get(status='APPROVED').planned_payment_date
        paid_on = self.today if planned.month != self.today.month else self.today - datetime.timedelta(days=40)
        assignment_mark_paid(user=self.user, assignment_id=assignment.id, paid_on=paid_on)

        sources = compliance_report_sources(user=self.user, month=paid_on.replace(day=1))
        self.assertEqual([(s.assignment_code, s.payment_date, s.assignment_status) for s in sources],
                         [(assignment.code, paid_on, 'PAID')])
        self.assertEqual(compliance_report_sources(user=self.user, month=planned.replace(day=1)), [])

    def test_month_mark_reported_marks_only_paid_fees(self):
        paid = make_contracted(self.user)
        assignment_mark_paid(user=self.user, assignment_id=paid.id, paid_on=self.today)
        other = make_admin()
        foreign = make_contracted(other)
        assignment_mark_paid(user=other, assignment_id=foreign.id, paid_on=self.today)

        self.assertEqual(compliance_month_mark_reported(user=self.user, month=self.month), 1)
        self.assertEqual(compliance_month_mark_reported(user=self.user, month=self.month), 0)   # repeat: nothing left

        paid.refresh_from_db()
        foreign.refresh_from_db()
        self.assertEqual((paid.status, foreign.status), (AssignmentStatus.REPORTED, AssignmentStatus.PAID))
