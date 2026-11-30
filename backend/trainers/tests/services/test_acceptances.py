"""Acceptance of the completed work (UC-B6)."""
from django.test import TestCase

from audit.models import AuditEvent
from shared.domain.errors import DomainError
from trainers.services.acceptances import acceptance_finalize, acceptance_start
from trainers.tests.helpers import AFTER_COURSE, DURING_COURSE, make_admin, make_assignment, make_completed, on_day


@on_day(AFTER_COURSE)
class AcceptanceTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.assignment = make_completed(self.user)

    def finalize(self, acceptance, **values):
        return acceptance_finalize(user=self.user, acceptance_id=acceptance.id,
                                   **{'result': 'ACCEPTED', 'acceptance_date': AFTER_COURSE, **values})

    def test_accept_moves_the_assignment_to_accepted(self, *_):
        acceptance = acceptance_start(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual((acceptance.version_no, acceptance.status), (1, 'DRAFT'))

        done = self.finalize(acceptance, delivered_volume=' 24 учебни часа ', remarks='')

        self.assertEqual((done.status, done.delivered_volume, done.remarks), ('ACCEPTED', '24 учебни часа', None))
        self.assertIsNotNone(done.locked_at)
        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.status, 'ACCEPTED')
        self.assertEqual(AuditEvent.objects.get(action='ACCEPTANCE_FINALIZED').after_json['status'], 'ACCEPTED')

    def test_remarks_are_required_unless_accepted_without_remarks(self, *_):
        acceptance = acceptance_start(user=self.user, assignment_id=self.assignment.id)
        for result in ('ACCEPTED_WITH_REMARKS', 'REJECTED'):
            with self.subTest(result=result), self.assertRaises(DomainError) as error:
                self.finalize(acceptance, result=result, remarks=' ')
            self.assertEqual(error.exception.code, 'REMARKS_REQUIRED')

    def test_rejected_stays_completed_and_a_new_version_can_start(self, *_):
        first = acceptance_start(user=self.user, assignment_id=self.assignment.id)
        self.finalize(first, result='REJECTED', remarks='Липсва модул 3', delivered_volume='18 часа')

        self.assignment.refresh_from_db()
        self.assertEqual(self.assignment.status, 'COMPLETED')
        second = acceptance_start(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual((second.version_no, second.delivered_volume), (2, '18 часа'))

    def test_one_draft_at_a_time_and_a_finalized_one_is_locked(self, *_):
        acceptance = acceptance_start(user=self.user, assignment_id=self.assignment.id)
        with self.assertRaises(DomainError) as error:
            acceptance_start(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual(error.exception.code, 'ACCEPTANCE_DRAFT_EXISTS')

        self.finalize(acceptance)
        with self.assertRaises(DomainError):
            self.finalize(acceptance)

    def test_the_date_must_be_within_the_service_and_not_in_the_future(self, *_):
        acceptance = acceptance_start(user=self.user, assignment_id=self.assignment.id)
        for date, code in ((AFTER_COURSE.replace(year=2028), 'ACCEPTANCE_DATE_IN_FUTURE'),
                           (self.assignment.service_start_date.replace(day=1), 'ACCEPTANCE_BEFORE_SERVICE')):
            with self.subTest(code=code), self.assertRaises(DomainError) as error:
                self.finalize(acceptance, acceptance_date=date)
            self.assertEqual(error.exception.code, code)


@on_day(DURING_COURSE)
class AcceptanceNeedsCompletedWorkTests(TestCase):
    def test_not_before_the_work_is_completed(self, *_):
        user = make_admin()
        with self.assertRaises(DomainError) as error:
            acceptance_start(user=user, assignment_id=make_assignment(user).id)
        self.assertEqual(error.exception.code, 'INVALID_STATE')
