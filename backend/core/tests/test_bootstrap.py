import os
from io import StringIO
from unittest import mock

from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.test import TestCase

from core.models import Company, User
from core.selectors.rbac import get_role_codes
from core.services.bootstrap import BootstrapError, bootstrap_admin
from core.tests.helpers import make_user

VALID = {
    'legal_name': 'Bootstrap Test EOOD',
    'eik': '200000001',
    'registered_address': 'Test Street 1, Test City',
    'default_currency': 'eur',
    'email': 'Admin@Example.test',
    'full_name': 'First Admin',
    'password': 'A-strong-test-password-42',
}


class BootstrapServiceTests(TestCase):
    def test_creates_company_and_active_user(self):
        company, user = bootstrap_admin(**VALID)

        self.assertEqual(company.default_currency, 'EUR')
        self.assertEqual(user.company, company)
        self.assertEqual(user.email, 'admin@example.test')
        self.assertEqual(user.status, User.Status.ACTIVE)
        self.assertTrue(user.check_password(VALID['password']))

    def test_first_user_gets_admin_and_accountant_roles(self):
        _, user = bootstrap_admin(**VALID)

        self.assertEqual(get_role_codes(user), ['ACCOUNTANT', 'ADMIN'])

    def test_refuses_when_users_already_exist(self):
        make_user()

        with self.assertRaises(BootstrapError):
            bootstrap_admin(**VALID)

    def test_weak_password_creates_nothing(self):
        with self.assertRaises(ValidationError):
            bootstrap_admin(**{**VALID, 'password': '12345678'})

        self.assertFalse(Company.objects.exists())
        self.assertFalse(User.objects.exists())


class BootstrapCommandTests(TestCase):
    args = [
        '--legal-name', VALID['legal_name'], '--eik', VALID['eik'], '--address', VALID['registered_address'],
        '--currency', 'EUR', '--email', VALID['email'], '--full-name', VALID['full_name'],
    ]

    def test_password_from_environment(self):
        out = StringIO()
        with mock.patch.dict(os.environ, {'BOOTSTRAP_ADMIN_PASSWORD': VALID['password']}):
            call_command('bootstrap_admin', *self.args, stdout=out)

        self.assertIn('admin@example.test', out.getvalue())
        self.assertTrue(User.objects.get().check_password(VALID['password']))

    def test_errors_are_reported_as_command_errors(self):
        make_user()
        with mock.patch.dict(os.environ, {'BOOTSTRAP_ADMIN_PASSWORD': VALID['password']}), \
                self.assertRaisesMessage(CommandError, 'already exist'):
            call_command('bootstrap_admin', *self.args)
