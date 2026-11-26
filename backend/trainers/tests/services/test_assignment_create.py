import datetime

from django.test import TestCase

from audit.models import AuditEvent
from courses.services.courses import change_status
from shared.domain.errors import DomainError
from trainers.models import Trainer
from trainers.services.assignments import assignment_cancel
from trainers.tests.helpers import make_admin, make_assignment, make_course, make_trainer


class AssignmentCreateTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.trainer = make_trainer(self.user)
        self.course = make_course(self.user)

    def assert_refused(self, code, **kwargs):
        with self.assertRaises(DomainError) as error:
            make_assignment(self.user, **{'trainer': self.trainer, 'course': self.course, **kwargs})
        self.assertEqual(error.exception.code, code)

    def test_draft_with_the_course_period_by_default(self):
        assignment = make_assignment(self.user, trainer=self.trainer, course=self.course)

        self.assertEqual((assignment.code, assignment.status), ('TAS-2026-0001', 'DRAFT'))
        self.assertEqual((assignment.service_start_date, assignment.service_end_date),
                         (self.course.start_date, self.course.end_date))
        event = AuditEvent.objects.get(action='ASSIGNMENT_CREATED')
        self.assertEqual((event.after_json['trainer'], event.after_json['course']), (self.trainer.code, self.course.code))

    def test_a_shorter_period_inside_the_course(self):
        assignment = make_assignment(self.user, trainer=self.trainer, course=self.course,
                                     service_start_date=datetime.date(2026, 12, 1))

        self.assertEqual(assignment.service_start_date, datetime.date(2026, 12, 1))

    def test_period_outside_the_course_is_refused(self):
        self.assert_refused('PERIOD_OUTSIDE_COURSE', service_end_date=datetime.date(2027, 3, 31))

    def test_same_trainer_twice_on_a_course_is_refused_until_cancelled(self):
        first = make_assignment(self.user, trainer=self.trainer, course=self.course)
        self.assert_refused('DUPLICATE_ACTIVE_ASSIGNMENT')

        assignment_cancel(user=self.user, assignment_id=first.id, reason='Wrong trainer')

        self.assertEqual(make_assignment(self.user, trainer=self.trainer, course=self.course).status, 'DRAFT')

    def test_another_trainer_on_the_same_course_is_fine(self):
        make_assignment(self.user, trainer=self.trainer, course=self.course)

        self.assertEqual(make_assignment(self.user, course=self.course).status, 'DRAFT')

    def test_inactive_trainer_or_cancelled_course_is_refused(self):
        Trainer.objects.filter(pk=self.trainer.pk).update(status='INACTIVE')
        self.trainer.refresh_from_db()
        self.assert_refused('TRAINER_NOT_ACTIVE')

        self.trainer = make_trainer(self.user)
        change_status(user=self.user, course_id=self.course.id, action='cancel', reason='No participants')
        self.assert_refused('COURSE_NOT_ASSIGNABLE')

    def test_other_company_trainer_or_course_is_not_found(self):
        self.assert_refused('NOT_FOUND', trainer=make_trainer(make_admin()))
