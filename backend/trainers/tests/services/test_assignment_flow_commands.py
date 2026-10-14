"""The assignment commands from contract to COMPLETED, and cancellation."""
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
    contract_sign,
)
from trainers.tests.helpers import DURING_COURSE, make_admin, make_assignment, make_contract_ready, on_day


class ContractPrepareTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def test_creates_version_1_with_a_snapshot_and_moves_to_contract_ready(self):
        assignment, contract = make_contract_ready(self.user)

        self.assertEqual(assignment.status, 'CONTRACT_READY')
        self.assertEqual((contract.contract_number, contract.version_no, contract.status, contract.currency),
                         (f'{assignment.code}/1', 1, 'DRAFT', 'EUR'))
        self.assertEqual((contract.effective_from, contract.effective_to),
                         (assignment.service_start_date, assignment.service_end_date))
        self.assertEqual(contract.terms_snapshot['gross_fee'], '1200.00')
        self.assertTrue(AuditEvent.objects.filter(action='CONTRACT_DRAFTED').exists())
        self.assertTrue(AuditEvent.objects.filter(action='ASSIGNMENT_CONTRACT_READY').exists())

    def test_the_draft_can_be_changed_until_signed(self):
        assignment, contract = make_contract_ready(self.user)

        changed = assignment_contract_prepare(user=self.user, assignment_id=assignment.id,
                                              gross_fee=Decimal('1500.00'), payment_due_days=30)

        self.assertEqual(changed.pk, contract.pk)
        self.assertEqual((changed.gross_fee, changed.payment_due_days), (Decimal('1500.00'), 30))
        self.assertEqual(TrainerContract.objects.count(), 1)
        event = AuditEvent.objects.get(action='CONTRACT_DRAFT_UPDATED')
        self.assertEqual((event.before_json['gross_fee'], event.after_json['gross_fee']), ('1200.00', '1500.00'))


@on_day(DURING_COURSE)
class SignActivateCompleteTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.assignment, self.contract = make_contract_ready(self.user)

    def test_full_flow_to_completed(self, *_):
        signed = contract_sign(user=self.user, contract_id=self.contract.id, signed_on=datetime.date(2026, 11, 20))
        self.assertEqual((signed.status, signed.signed_at.date()), ('SIGNED', datetime.date(2026, 11, 20)))
        self.assertIsNotNone(signed.locked_at)

        self.assertEqual(assignment_activate(user=self.user, assignment_id=self.assignment.id).status, 'ACTIVE')
        completed = assignment_complete(user=self.user, assignment_id=self.assignment.id)

        self.assertEqual(completed.status, 'COMPLETED')
        self.assertIsNotNone(completed.completed_at)
        self.assertEqual(completed.lock_version, 5)  # prepare, sign, activate, complete
        actions = list(AuditEvent.objects.filter(resource_type='TrainerAssignment')
                       .order_by('occurred_at').values_list('action', flat=True))
        self.assertEqual(actions, ['ASSIGNMENT_CREATED', 'ASSIGNMENT_CONTRACT_READY', 'ASSIGNMENT_CONTRACTED',
                                   'ASSIGNMENT_ACTIVE', 'ASSIGNMENT_COMPLETED'])

    def test_a_signed_contract_cannot_be_changed_or_signed_again(self, *_):
        contract_sign(user=self.user, contract_id=self.contract.id)

        for command in (
            lambda: assignment_contract_prepare(user=self.user, assignment_id=self.assignment.id,
                                                gross_fee=Decimal('1.00'), payment_due_days=1),
            lambda: contract_sign(user=self.user, contract_id=self.contract.id),
        ):
            with self.assertRaises(DomainError) as error:
                command()
            self.assertEqual(error.exception.code, 'INVALID_STATE')

    def test_signing_in_the_future_is_refused(self, *_):
        with self.assertRaises(DomainError) as error:
            contract_sign(user=self.user, contract_id=self.contract.id, signed_on=DURING_COURSE + datetime.timedelta(1))
        self.assertEqual((error.exception.code, error.exception.http_status), ('SIGNED_IN_FUTURE', 422))

    def test_steps_cannot_be_skipped(self, *_):
        with self.assertRaises(DomainError) as error:
            assignment_complete(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual(error.exception.details['current_state'], 'CONTRACT_READY')


@on_day(datetime.date(2026, 10, 14))
class ActivateBeforeStartTests(TestCase):
    def test_activation_waits_for_the_start_date(self, *_):
        user = make_admin()
        assignment, contract = make_contract_ready(user)
        contract_sign(user=user, contract_id=contract.id)

        with self.assertRaises(DomainError) as error:
            assignment_activate(user=user, assignment_id=assignment.id)
        self.assertEqual(error.exception.code, 'SERVICE_NOT_STARTED')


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

    def test_cancelling_terminates_a_signed_contract(self, *_):
        assignment, contract = make_contract_ready(self.user)
        contract_sign(user=self.user, contract_id=contract.id)

        assignment_cancel(user=self.user, assignment_id=assignment.id, reason='Trainer withdrew')

        contract.refresh_from_db()
        self.assertEqual(contract.status, 'TERMINATED')

    def test_cancelling_cancels_a_draft_contract(self, *_):
        assignment, contract = make_contract_ready(self.user)

        assignment_cancel(user=self.user, assignment_id=assignment.id, reason='x')

        contract.refresh_from_db()
        self.assertEqual(contract.status, 'CANCELLED')

    def test_reason_required_and_not_after_start(self, *_):
        assignment, contract = make_contract_ready(self.user)
        with self.assertRaises(DomainError) as error:
            assignment_cancel(user=self.user, assignment_id=assignment.id, reason='  ')
        self.assertEqual(error.exception.code, 'REASON_REQUIRED')

        contract_sign(user=self.user, contract_id=contract.id)
        assignment_activate(user=self.user, assignment_id=assignment.id)
        with self.assertRaises(DomainError) as error:
            assignment_cancel(user=self.user, assignment_id=assignment.id, reason='Too late')
        self.assertEqual(error.exception.code, 'INVALID_STATE')
