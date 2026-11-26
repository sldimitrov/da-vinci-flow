import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from core.rbac import ROLE_PERMISSIONS, Perm, RoleCode
from trainers.domain.assignment_flow import AssignmentFacts, allowed_actions, blockers, period_errors

START = datetime.date(2026, 11, 2)
ADMIN = set(ROLE_PERMISSIONS[RoleCode.ADMIN])
ACCOUNTANT = set(ROLE_PERMISSIONS[RoleCode.ACCOUNTANT])


def facts(status, today=START, **extra):
    return AssignmentFacts(status=status, service_start_date=START, today=today, **extra)


class AllowedActionsTests(SimpleTestCase):
    def test_each_status_offers_its_next_steps(self):
        """ADR-0002: run the course, accept, calculate, then the contract; ADR-0004: paid, then reported."""
        expected = {
            'DRAFT': ['activate', 'update_fee_share', 'cancel'],
            'ACTIVE': ['complete', 'update_fee_share'],
            'COMPLETED': ['update_fee_share', 'start_acceptance'],
            'ACCEPTED': ['update_fee_share'],
            'CALCULATED': ['prepare_contract'],
            'CONTRACT_READY': ['prepare_contract', 'sign_contract'],
            'CONTRACTED': ['mark_paid'],
            'PAID': ['undo_payment', 'mark_reported'],
            'REPORTED': [],
            'CANCELLED': [],
        }
        for status, actions in expected.items():
            with self.subTest(status=status):
                self.assertEqual(allowed_actions(facts(status, declaration_confirmed=True), ADMIN), actions)

    def test_an_acceptance_in_progress_is_finalized_not_started_again(self):
        self.assertEqual(allowed_actions(facts('COMPLETED', acceptance_status='DRAFT'), ADMIN),
                         ['update_fee_share', 'finalize_acceptance'])
        # After a rejection a new acceptance can be started.
        self.assertIn('start_acceptance', allowed_actions(facts('COMPLETED', acceptance_status='REJECTED'), ADMIN))

    def test_the_accountant_calculates_and_approves(self):
        ready = facts('ACCEPTED', declaration_confirmed=True)
        self.assertEqual(allowed_actions(ready, ACCOUNTANT), ['calculate'])
        self.assertEqual(allowed_actions(facts('ACCEPTED', declaration_confirmed=True, calculation_status='DRAFT'),
                                         ACCOUNTANT), ['calculate', 'approve_calculation'])
        self.assertNotIn('calculate', allowed_actions(ready, ADMIN))

    def test_calculation_waits_for_the_declaration_and_full_shares(self):
        missing = facts('ACCEPTED', course_shares_total=Decimal('90'))

        self.assertEqual(allowed_actions(missing, ACCOUNTANT), [])
        self.assertEqual(blockers(missing), ['DECLARATION_NOT_CONFIRMED', 'FEE_SHARES_NOT_100'])
        self.assertEqual(blockers(facts('ACCEPTED', declaration_confirmed=True)), [])

    def test_signing_needs_contract_approve(self):
        self.assertNotIn('sign_contract', allowed_actions(facts('CONTRACT_READY'), {Perm.ASSIGNMENT_WRITE}))

    def test_read_only_user_gets_no_actions(self):
        self.assertEqual(allowed_actions(facts('DRAFT'), {Perm.TRAINER_READ}), [])

    def test_activation_waits_for_the_start_date(self):
        before = facts('DRAFT', today=START - datetime.timedelta(days=1))

        self.assertEqual(allowed_actions(before, ADMIN), ['update_fee_share', 'cancel'])
        self.assertEqual(blockers(before), ['SERVICE_NOT_STARTED'])
        self.assertEqual(blockers(facts('DRAFT')), [])


class PeriodErrorsTests(SimpleTestCase):
    COURSE = {'course_start': datetime.date(2026, 11, 2), 'course_end': datetime.date(2027, 2, 26)}

    def test_inside_the_course_is_fine(self):
        self.assertEqual(period_errors(**self.COURSE, start=datetime.date(2026, 12, 1),
                                       end=datetime.date(2027, 1, 31)), [])

    def test_outside_or_reversed(self):
        self.assertEqual(period_errors(**self.COURSE, start=datetime.date(2026, 10, 1),
                                       end=datetime.date(2026, 12, 1)), ['PERIOD_OUTSIDE_COURSE'])
        self.assertEqual(period_errors(**self.COURSE, start=datetime.date(2026, 12, 1),
                                       end=datetime.date(2026, 11, 30)), ['PERIOD_END_BEFORE_START'])
