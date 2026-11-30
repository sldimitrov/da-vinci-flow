import datetime
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from audit.models import AuditEvent
from core.tests.helpers import make_company
from courses.models import Course
from courses.services.courses import change_status
from courses.tests.helpers import make_admin, make_course
from shared.domain.errors import DomainError


class CreateCourseTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def test_creates_a_draft_with_the_next_code_and_audits_it(self):
        course = make_course(self.user, standard_price=Decimal('450.00'), currency='eur')

        self.assertEqual(course.code, 'CRS-2026-0001')
        self.assertEqual(course.status, Course.Status.DRAFT)
        self.assertEqual(course.company, self.user.company)
        self.assertEqual(course.currency, 'EUR')
        self.assertEqual(course.created_by, self.user)
        event = AuditEvent.objects.get(action='COURSE_CREATED')
        self.assertEqual(event.resource_id, course.id)
        self.assertEqual(event.after_json['standard_price'], '450.00')
        self.assertEqual(event.after_json['status'], 'DRAFT')

    def test_code_year_follows_the_start_date(self):
        course = make_course(self.user, start_date=datetime.date(2027, 1, 10), end_date=datetime.date(2027, 3, 1))

        self.assertEqual(course.code, 'CRS-2027-0001')

    def test_end_before_start_is_refused(self):
        with self.assertRaises(DomainError) as error:
            make_course(self.user, start_date=datetime.date(2026, 5, 2), end_date=datetime.date(2026, 5, 1))

        self.assertEqual(error.exception.code, 'COURSE_INVALID_DATES')
        self.assertFalse(Course.objects.exists())


class ChangeStatusTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.course = make_course(self.user)

    def change(self, action, reason=None, course=None):
        return change_status(user=self.user, course_id=(course or self.course).id, action=action, reason=reason)

    def test_full_happy_path_with_audit(self):
        for action, status in [('open', 'OPEN'), ('start', 'ACTIVE'), ('complete', 'COMPLETED'), ('archive', 'ARCHIVED')]:
            course = self.change(action)
            self.assertEqual(course.status, status)

        self.assertEqual(course.lock_version, 5)
        self.assertEqual(course.updated_by, self.user)
        self.assertEqual(
            list(AuditEvent.objects.order_by('occurred_at').values_list('action', flat=True)),
            ['COURSE_CREATED', 'COURSE_OPENED', 'COURSE_STARTED', 'COURSE_COMPLETED', 'COURSE_ARCHIVED'],
        )
        event = AuditEvent.objects.get(action='COURSE_STARTED')
        self.assertEqual((event.before_json, event.after_json), ({'status': 'OPEN'}, {'status': 'ACTIVE'}))

    def test_invalid_transition_is_a_conflict_and_changes_nothing(self):
        with self.assertRaises(DomainError) as error:
            self.change('start')  # DRAFT can't start

        self.assertEqual(error.exception.code, 'COURSE_INVALID_STATE')
        self.assertEqual(error.exception.http_status, 409)
        self.assertEqual(error.exception.details['current_state'], 'DRAFT')
        self.course.refresh_from_db()
        self.assertEqual(self.course.status, 'DRAFT')

    def test_active_course_cannot_be_cancelled(self):
        self.change('open')
        self.change('start')

        with self.assertRaises(DomainError):
            self.change('cancel', reason='Too few participants')

    def test_cancel_requires_a_reason_and_records_it(self):
        with self.assertRaises(DomainError) as error:
            self.change('cancel', reason='   ')
        self.assertEqual(error.exception.code, 'COURSE_REASON_REQUIRED')

        self.change('cancel', reason='Too few participants')

        event = AuditEvent.objects.get(action='COURSE_CANCELLED')
        self.assertEqual(event.metadata_json, {'reason': 'Too few participants'})

    def test_other_companies_courses_are_not_found(self):
        stranger = make_admin(company=make_company())

        with self.assertRaises(DomainError) as error:
            change_status(user=stranger, course_id=self.course.id, action='open')

        self.assertEqual(error.exception.http_status, 404)


class CourseConstraintTests(TestCase):
    """The database itself enforces the spec 07 §5.1 rules."""

    def setUp(self):
        self.course = make_course(make_admin())

    def assert_rejected(self, **values):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Course.objects.filter(pk=self.course.pk).update(**values)

    def test_rules(self):
        self.assert_rejected(end_date=datetime.date(2020, 1, 1))
        self.assert_rejected(standard_price=Decimal('-1'))
        self.assert_rejected(currency='eur')
        self.assert_rejected(status='DELETED')

    def test_code_is_unique_per_company(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Course.objects.create(
                company=self.course.company, code=self.course.code, name='Copy',
                start_date=self.course.start_date, end_date=self.course.end_date,
                currency='EUR', created_by=self.course.created_by,
            )
