import datetime

from django.test import SimpleTestCase

from core.rbac import Perm
from trainers.domain.assignment_flow import AssignmentFacts, allowed_actions, blockers, period_errors

START = datetime.date(2026, 11, 2)
ADMIN = {Perm.ASSIGNMENT_WRITE, Perm.CONTRACT_APPROVE}


def facts(status, today=START):
    return AssignmentFacts(status=status, service_start_date=START, today=today)


class AllowedActionsTests(SimpleTestCase):
    def test_each_status_offers_its_next_steps(self):
        expected = {
            'DRAFT': ['prepare_contract', 'cancel'],
            'CONTRACT_READY': ['prepare_contract', 'sign_contract', 'cancel'],
            'CONTRACTED': ['activate', 'cancel'],
            'ACTIVE': ['complete'],
            'COMPLETED': [],
            'CANCELLED': [],
        }
        for status, actions in expected.items():
            with self.subTest(status=status):
                self.assertEqual(allowed_actions(facts(status), ADMIN), actions)

    def test_signing_needs_contract_approve(self):
        self.assertNotIn('sign_contract', allowed_actions(facts('CONTRACT_READY'), {Perm.ASSIGNMENT_WRITE}))

    def test_read_only_user_gets_no_actions(self):
        self.assertEqual(allowed_actions(facts('DRAFT'), {Perm.TRAINER_READ}), [])

    def test_activation_waits_for_the_start_date(self):
        before = facts('CONTRACTED', today=START - datetime.timedelta(days=1))

        self.assertEqual(allowed_actions(before, ADMIN), ['cancel'])
        self.assertEqual(blockers(before), ['SERVICE_NOT_STARTED'])
        self.assertEqual(blockers(facts('CONTRACTED')), [])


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
