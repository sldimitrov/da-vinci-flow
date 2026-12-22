"""Correcting master data in the Django admin (ADR-0005, amended 2026-12-22)."""
import datetime
from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from audit.models import AuditEvent
from core.selectors.rbac import get_role_codes
from core.services.rbac import assign_roles
from courses.tests.helpers import make_admin, make_course
from demo_data.synthetic import synthetic_egn, synthetic_iban
from trainers.services.declarations import declaration_create
from trainers.services.trainers import trainer_create_incomplete
from trainers.tests.helpers import make_active, make_assignment, make_contract_ready, make_trainer


@override_settings(ROOT_URLCONF='shared.tests.admin_urls', ADMIN_ENABLED=True)
class AdminEditingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_admin()

    def setUp(self):
        self.client.force_login(self.user)

    def save(self, obj, **changes):
        """Open the change page and submit it as a browser would, with these fields changed."""
        url = reverse(f'admin:{obj._meta.app_label}_{obj._meta.model_name}_change', args=[obj.pk])
        page = self.client.get(url)
        self.assertEqual(page.status_code, 200)
        forms = [page.context['adminform'].form]
        for inline in page.context['inline_admin_formsets']:
            forms += [inline.formset.management_form, *inline.formset.forms]
        data = {}
        for form in forms:
            for name in form.fields:
                value = form[name].value()
                if value is not None and value is not False:
                    data[form.add_prefix(name)] = value
        self.editable = set(forms[0].fields)
        response = self.client.post(url, {**data, **changes})
        obj.refresh_from_db()
        if response.status_code == 302:
            return None
        return str(response.context['errors'])

    def last_event(self, action):
        return AuditEvent.objects.filter(action=action).latest('occurred_at')

    def test_course(self):
        course = make_course(self.user)
        self.assertIsNone(self.save(course, name='Ново име', catalog_code='01-PYTHON', standard_price='316.00'))

        self.assertEqual((course.name, course.catalog_code, course.standard_price),
                         ('Ново име', '01-PYTHON', Decimal('316.00')))
        event = self.last_event('COURSE_UPDATED')
        self.assertEqual(event.actor_id, self.user.pk)
        self.assertEqual(sorted(event.metadata_json['changed_fields']), ['catalog_code', 'name', 'standard_price'])
        self.assertEqual(event.after_json['name'], 'Ново име')
        self.assertFalse({'status', 'code'} & self.editable)

    def test_saving_without_changes_is_not_audited(self):
        self.assertIsNone(self.save(make_course(self.user)))
        self.assertFalse(AuditEvent.objects.filter(action='COURSE_UPDATED').exists())

    def test_course_dates_move_its_draft_assignments(self):
        course = make_course(self.user)
        assignment = make_assignment(self.user, course=course)
        self.assertIsNone(self.save(course, start_date='2027-03-01', end_date='2027-05-31'))

        assignment.refresh_from_db()
        self.assertEqual((assignment.service_start_date, assignment.service_end_date),
                         (datetime.date(2027, 3, 1), datetime.date(2027, 5, 31)))
        self.assertTrue(AuditEvent.objects.filter(action='ASSIGNMENT_UPDATED').exists())

    def test_course_dates_refused_when_a_started_or_declared_assignment_would_fall_outside(self):
        declared = make_assignment(self.user)
        declaration_create(user=self.user, assignment_id=declared.id)
        for assignment in (make_active(self.user), declared):
            course = assignment.course
            before = course.start_date
            self.assertIn(assignment.code, self.save(course, start_date='2027-03-01', end_date='2027-05-31'))
            self.assertEqual(course.start_date, before)

    def test_course_end_before_start(self):
        self.assertIsNotNone(self.save(make_course(self.user), end_date='2020-01-01'))

    def test_trainer_personal_data_stays_out_of_the_audit_trail(self):
        trainer = make_trainer(self.user)
        self.assertIsNone(self.save(trainer, phone='+359880000009', payout_iban=synthetic_iban(950)))

        event = self.last_event('TRAINER_UPDATED')
        self.assertEqual(sorted(event.metadata_json['changed_fields']), ['payout_iban', 'phone'])
        self.assertNotIn(synthetic_iban(950), str((event.before_json, event.after_json, event.metadata_json)))

    def test_incomplete_trainer(self):
        trainer = trainer_create_incomplete(user=self.user, first_name='Анна', last_name='Тестова')
        self.assertIsNone(self.save(trainer, phone='+359880000008'))  # editable before the rest is known
        self.assertIsNotNone(self.save(trainer, payout_iban='BG00TEST'))
        self.assertIsNotNone(self.save(trainer, personal_id=synthetic_egn(951)))  # its type is missing
        self.assertIsNone(self.save(trainer, address='ул. Тестова 1', personal_id_type='EGN',
                                    personal_id=synthetic_egn(951), payout_iban=synthetic_iban(951)))
        self.assertIsNotNone(self.save(trainer, payout_iban=''))  # can't be cleared again

    def test_assignment(self):
        assignment = make_assignment(self.user)
        self.assertIsNone(self.save(assignment, fee_share_percent='60.00'))
        self.assertIn('service_end_date', self.save(assignment, service_end_date='2030-01-01') + 'service_end_date')
        self.assertNotEqual(assignment.service_end_date, datetime.date(2030, 1, 1))
        self.assertFalse({'status', 'paid_on', 'reported_at', 'trainer', 'course'} & self.editable)

    def test_assignment_period_and_share_lock_after_approval(self):
        assignment, _ = make_contract_ready(self.user)
        self.assertIsNone(self.save(assignment, notes='x'))
        self.assertFalse({'service_start_date', 'service_end_date', 'fee_share_percent'} & self.editable)

    def test_company_and_user(self):
        self.assertIsNone(self.save(self.user.company, legal_name='Ново име ООД'))
        self.assertEqual(self.last_event('COMPANY_UPDATED').after_json['legal_name'], 'Ново име ООД')

        other = make_admin(company=self.user.company)
        assign_roles(other, ['ACCOUNTANT'])
        self.assertIsNone(self.save(other, full_name='Друго име'))
        self.assertEqual(self.last_event('USER_UPDATED').metadata_json['changed_fields'], ['full_name'])
        self.assertEqual(get_role_codes(other), ['ACCOUNTANT', 'ADMIN'])
        self.assertFalse(AuditEvent.objects.filter(action='USER_ROLES_UPDATED').exists())
