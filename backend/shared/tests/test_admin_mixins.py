"""The admin pages: add/edit sets company, code and audit columns; workflow
fields stay read-only; the trainer form runs the same identity checks as the service."""
import datetime
from types import SimpleNamespace

from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory, TestCase

from courses.admin import CourseAdmin
from courses.models import Course
from courses.tests.helpers import make_admin, make_course
from demo_data.synthetic import synthetic_egn, synthetic_iban
from participants.admin import EnrollmentAdmin
from participants.models import Enrollment
from participants.services.participants import create_participant
from trainers.admin import FeeCalculationAdmin, TrainerAdmin
from trainers.models import FeeCalculation, Trainer


class AdminMixinTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.request = RequestFactory().get('/admin/')
        self.request.user = self.user
        self.site = AdminSite()

    def test_new_course_gets_company_creator_and_code(self):
        model_admin = CourseAdmin(Course, self.site)
        course = Course(name='Python', start_date=datetime.date(2027, 3, 1), end_date=datetime.date(2027, 4, 1),
                        currency='EUR')

        model_admin.save_model(self.request, course, form=None, change=False)

        course.refresh_from_db()
        self.assertEqual((course.company, course.created_by, course.code),
                         (self.user.company, self.user, 'CRS-2027-0001'))

    def test_edit_sets_updated_by_and_bumps_lock_version(self):
        model_admin = CourseAdmin(Course, self.site)
        course = make_course(self.user)
        course.name = 'New name'

        model_admin.save_model(self.request, course, form=SimpleNamespace(changed_data=['name']), change=True)

        course.refresh_from_db()
        self.assertEqual((course.name, course.updated_by, course.lock_version), ('New name', self.user, 2))

    def test_status_and_code_are_read_only(self):
        readonly = CourseAdmin(Course, self.site).get_readonly_fields(self.request)

        self.assertTrue({'code', 'status', 'lock_version', 'created_by'} <= set(readonly))

    def test_lists_only_the_users_company(self):
        make_course(self.user)
        make_course(make_admin())

        self.assertEqual(CourseAdmin(Course, self.site).get_queryset(self.request).count(), 1)

    def test_enrollment_price_and_course_are_read_only_after_add(self):
        course = make_course(self.user)
        participant = create_participant(user=self.user, first_name='Мария', last_name='Петрова')
        model_admin = EnrollmentAdmin(Enrollment, self.site)
        enrollment = Enrollment(course=course, participant=participant)

        model_admin.save_model(self.request, enrollment, form=None, change=False)

        self.assertEqual((enrollment.code[:4], enrollment.currency), ('ENR-', course.currency))
        readonly = set(model_admin.get_readonly_fields(self.request, enrollment))
        self.assertTrue({'agreed_price', 'course', 'participant', 'status'} <= readonly)

    def test_calculations_are_view_only(self):
        model_admin = FeeCalculationAdmin(FeeCalculation, self.site)

        self.assertFalse(model_admin.has_add_permission(self.request))
        self.assertFalse(model_admin.has_change_permission(self.request))
        self.assertFalse(model_admin.has_delete_permission(self.request))


class TrainerAdminFormTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        request = RequestFactory().get('/admin/')
        request.user = self.user
        self.form_class = TrainerAdmin(Trainer, AdminSite()).get_form(request)

    def _data(self, **overrides):
        return {'first_name': 'Георги', 'last_name': 'Иванов', 'address': 'ул. Тестова 1', 'personal_id_type': 'EGN',
                'personal_id': synthetic_egn(1), 'payout_iban': synthetic_iban(1), **overrides}

    def test_valid_identity_passes_normalized(self):
        form = self.form_class(data=self._data(payout_iban=' ' + synthetic_iban(1).lower()))

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['payout_iban'], synthetic_iban(1))

    def test_invalid_egn_and_iban_are_rejected(self):
        form = self.form_class(data=self._data(personal_id='1234567890', payout_iban='BG00XXXX'))

        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {'personal_id', 'payout_iban'})
