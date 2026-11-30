"""The assignment commands in the ADR-0002 order: activate → complete → (accept, calculate) → contract → sign."""
import datetime
from decimal import Decimal

from django.test import TestCase

from audit.models import AuditEvent
from shared.domain.errors import DomainError
from trainers.models import TrainerContract
from trainers.services.assignments import (
    assignment_activate,
    assignment_cancel,
    assignment_complete,
    assignment_contract_prepare,
    assignment_fee_share_update,
    contract_sign,
)
from trainers.tests.helpers import (
    DURING_COURSE,
    make_active,
    make_admin,
    make_assignment,
    make_calculated,
    make_contract_ready,
    on_day,
)


@on_day(DURING_COURSE)
class ActivateCompleteTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.assignment = make_assignment(self.user)

    def test_activate_without_a_contract_then_complete(self, *_):
        self.assertEqual(assignment_activate(user=self.user, assignment_id=self.assignment.id).status, 'ACTIVE')
        completed = assignment_complete(user=self.user, assignment_id=self.assignment.id)

        self.assertEqual(completed.status, 'COMPLETED')
        self.assertIsNotNone(completed.completed_at)
        self.assertFalse(TrainerContract.objects.exists())
        actions = list(AuditEvent.objects.filter(resource_type='TrainerAssignment')
                       .order_by('occurred_at').values_list('action', flat=True))
        self.assertEqual(actions, ['ASSIGNMENT_CREATED', 'ASSIGNMENT_ACTIVE', 'ASSIGNMENT_COMPLETED'])

    def test_steps_cannot_be_skipped(self, *_):
        with self.assertRaises(DomainError) as error:
            assignment_complete(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual(error.exception.details['current_state'], 'DRAFT')

    def test_no_contract_before_the_fee_is_approved(self, *_):
        with self.assertRaises(DomainError) as error:
            assignment_contract_prepare(user=self.user, assignment_id=self.assignment.id, payment_due_days=14)
        self.assertEqual(error.exception.code, 'INVALID_STATE')


@on_day(datetime.date(2026, 10, 14))
class ActivateBeforeStartTests(TestCase):
    def test_activation_waits_for_the_start_date(self, *_):
        user = make_admin()
        assignment = make_assignment(user)

        with self.assertRaises(DomainError) as error:
            assignment_activate(user=user, assignment_id=assignment.id)
        self.assertEqual(error.exception.code, 'SERVICE_NOT_STARTED')


class ContractFromCalculationTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def test_the_contract_takes_the_approved_gross(self):
        assignment, contract = make_contract_ready(self.user)

        self.assertEqual(assignment.status, 'CONTRACT_READY')
        self.assertEqual((contract.contract_number, contract.version_no, contract.status, contract.currency),
                         (f'{assignment.code}/1', 1, 'DRAFT', 'EUR'))
        self.assertEqual(contract.gross_fee, Decimal('1200.00'))
        self.assertEqual(contract.fee_calculation.status, 'APPROVED')
        self.assertEqual((contract.effective_from, contract.effective_to),
                         (assignment.service_start_date, assignment.service_end_date))
        self.assertEqual((contract.terms_snapshot['gross_fee'], contract.terms_snapshot['fee_calculation_version']),
                         ('1200.00', 1))
        self.assertTrue(AuditEvent.objects.filter(action='CONTRACT_DRAFTED').exists())

    def test_the_draft_terms_can_be_changed_until_signed_but_not_the_fee(self):
        assignment, contract = make_contract_ready(self.user)

        changed = assignment_contract_prepare(user=self.user, assignment_id=assignment.id, payment_due_days=30)

        self.assertEqual(changed.pk, contract.pk)
        self.assertEqual((changed.gross_fee, changed.payment_due_days), (Decimal('1200.00'), 30))
        self.assertEqual(TrainerContract.objects.count(), 1)
        event = AuditEvent.objects.get(action='CONTRACT_DRAFT_UPDATED')
        self.assertEqual((event.before_json['payment_due_days'], event.after_json['payment_due_days']), (14, 30))

    @on_day(DURING_COURSE)
    def test_sign_locks_the_contract(self, *_):
        assignment, contract = make_contract_ready(self.user)

        signed = contract_sign(user=self.user, contract_id=contract.id, signed_on=datetime.date(2026, 11, 20))

        self.assertEqual((signed.status, signed.signed_at.date()), ('SIGNED', datetime.date(2026, 11, 20)))
        self.assertIsNotNone(signed.locked_at)
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, 'CONTRACTED')
        for command in (
            lambda: assignment_contract_prepare(user=self.user, assignment_id=assignment.id, payment_due_days=1),
            lambda: contract_sign(user=self.user, contract_id=contract.id),
        ):
            with self.assertRaises(DomainError) as error:
                command()
            self.assertEqual(error.exception.code, 'INVALID_STATE')

    @on_day(DURING_COURSE)
    def test_signing_in_the_future_is_refused(self, *_):
        _, contract = make_contract_ready(self.user)

        with self.assertRaises(DomainError) as error:
            contract_sign(user=self.user, contract_id=contract.id, signed_on=DURING_COURSE + datetime.timedelta(1))
        self.assertEqual((error.exception.code, error.exception.http_status), ('SIGNED_IN_FUTURE', 422))


class FeeShareTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def test_change_the_share_until_the_fee_is_approved(self):
        assignment = make_assignment(self.user)

        updated = assignment_fee_share_update(user=self.user, assignment_id=assignment.id,
                                              fee_share_percent=Decimal('70'))

        self.assertEqual((updated.fee_share_percent, updated.lock_version), (Decimal('70'), 2))
        event = AuditEvent.objects.get(action='ASSIGNMENT_FEE_SHARE_UPDATED')
        self.assertEqual((event.before_json, event.after_json),
                         ({'fee_share_percent': '100.00'}, {'fee_share_percent': '70'}))

        calculated = make_calculated(self.user)
        with self.assertRaises(DomainError) as error:
            assignment_fee_share_update(user=self.user, assignment_id=calculated.id, fee_share_percent=Decimal('50'))
        self.assertEqual(error.exception.code, 'INVALID_STATE')


@on_day(DURING_COURSE)
class CancelTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def test_cancel_a_draft_assignment(self, *_):
        assignment = make_assignment(self.user)

        cancelled = assignment_cancel(user=self.user, assignment_id=assignment.id, reason='Course merged')

        self.assertEqual(cancelled.status, 'CANCELLED')
        event = AuditEvent.objects.get(action='ASSIGNMENT_CANCELLED')
        self.assertEqual(event.metadata_json['reason'], 'Course merged')

    def test_reason_required_and_not_once_the_course_runs(self, *_):
        assignment = make_assignment(self.user)
        with self.assertRaises(DomainError) as error:
            assignment_cancel(user=self.user, assignment_id=assignment.id, reason='  ')
        self.assertEqual(error.exception.code, 'REASON_REQUIRED')

        active = make_active(self.user)
        with self.assertRaises(DomainError) as error:
            assignment_cancel(user=self.user, assignment_id=active.id, reason='Too late')
        self.assertEqual(error.exception.code, 'INVALID_STATE')
