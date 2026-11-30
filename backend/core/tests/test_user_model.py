from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, override_settings

from core.models import User
from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_company, make_user

PASSWORD = 'Test-password-42'


class UserModelTests(TestCase):
    def test_auth_user_model_is_the_custom_user(self):
        self.assertIs(get_user_model(), User)

    def test_id_is_a_uuid_and_user_belongs_to_a_company(self):
        company = make_company()
        user = make_user(company=company)

        self.assertEqual(len(str(user.id)), 36)
        self.assertEqual(user.company, company)

    def test_email_is_stored_lowercase(self):
        self.assertEqual(make_user(email='  Maria.Ivanova@Example.TEST ').email, 'maria.ivanova@example.test')

    def test_email_is_unique_regardless_of_case(self):
        make_user(email='same@example.test')
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user(email='SAME@example.test')

    def test_database_rejects_mixed_case_email_written_directly(self):
        user = make_user()
        with self.assertRaises(IntegrityError), transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("UPDATE users SET email = 'Mixed@Example.test' WHERE id = %s", [user.id])

    def test_failed_attempts_cannot_be_negative(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user(failed_attempts=-1)

    def test_status_must_be_known(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user(status='DELETED')

    def test_passwords_are_hashed_with_argon2(self):
        user = make_user()

        self.assertTrue(user.password.startswith('argon2$argon2id$'))
        self.assertIsNotNone(user.password_changed_at)

    def test_createsuperuser_is_replaced_by_bootstrap_admin(self):
        with self.assertRaisesMessage(NotImplementedError, 'bootstrap_admin'):
            User.objects.create_superuser('a@example.test', 'A', None)


class LoginTests(TestCase):
    def test_login_with_email_in_any_case(self):
        user = make_user(email='login@example.test', password=PASSWORD)

        self.assertEqual(authenticate(email='LOGIN@Example.test', password=PASSWORD), user)

    def test_wrong_password_is_refused(self):
        make_user(email='login@example.test', password=PASSWORD)

        self.assertIsNone(authenticate(email='login@example.test', password='wrong'))

    def test_locked_and_disabled_users_cannot_log_in(self):
        for status in (User.Status.LOCKED, User.Status.DISABLED):
            with self.subTest(status=status):
                make_user(email=f'{status.lower()}@example.test', password=PASSWORD, status=status)

                self.assertIsNone(authenticate(email=f'{status.lower()}@example.test', password=PASSWORD))


class AdminAccessTests(TestCase):
    """Admin only when ADMIN_ENABLED, and only for the ADMIN role (ADR-0001 decision 9, ADR-0005)."""

    def _admin_user(self, **kwargs):
        user = make_user(**kwargs)
        assign_roles(user, [RoleCode.ADMIN])
        return user

    @override_settings(ADMIN_ENABLED=True)
    def test_admin_role_can_use_admin_when_enabled(self):
        user = self._admin_user()

        self.assertTrue(user.is_staff)
        self.assertTrue(user.has_perm('core.change_company'))
        self.assertTrue(user.has_module_perms('core'))

    @override_settings(ADMIN_ENABLED=True)
    def test_users_without_admin_role_cannot_use_admin(self):
        accountant = make_user(email='accountant@example.test')
        assign_roles(accountant, [RoleCode.ACCOUNTANT])

        for user in (make_user(email='no-roles@example.test'), accountant):
            with self.subTest(email=user.email):
                self.assertFalse(user.is_staff)
                self.assertFalse(user.has_perm('core.change_company'))
                self.assertFalse(user.has_module_perms('core'))

    @override_settings(ADMIN_ENABLED=True)
    def test_inactive_users_cannot_use_admin(self):
        self.assertFalse(self._admin_user(status=User.Status.DISABLED).is_staff)

    @override_settings(ADMIN_ENABLED=False)
    def test_nobody_can_use_admin_when_disabled(self):
        user = self._admin_user()

        self.assertFalse(user.is_staff)
        self.assertFalse(user.has_perm('core.change_company'))
        self.assertFalse(user.has_module_perms('core'))
