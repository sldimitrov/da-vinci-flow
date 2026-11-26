from io import StringIO

from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.models import Permission, Role, UserRole
from core.rbac import ALL_PERMISSIONS, ROLE_PERMISSIONS, Perm, RoleCode
from core.selectors.rbac import get_permission_codes, get_role_codes
from core.services.rbac import assign_roles
from core.tests.helpers import make_user


class SeedTests(TestCase):
    """Migration 0003 must create exactly what core.rbac describes."""

    def test_all_permission_codes_exist(self):
        self.assertEqual(sorted(Permission.objects.values_list('code', flat=True)), ALL_PERMISSIONS)

    def test_roles_have_exactly_their_permissions(self):
        for role_code, codes in ROLE_PERMISSIONS.items():
            with self.subTest(role=role_code):
                role = Role.objects.get(code=role_code)
                self.assertEqual(sorted(role.permissions.values_list('code', flat=True)), codes)

    def test_admin_cannot_calculate_or_approve_fees(self):
        # Separation of duties (spec 03 B-CMD-11/12, spec 06 §4.1).
        admin_codes = set(ROLE_PERMISSIONS[RoleCode.ADMIN])
        self.assertNotIn(Perm.CALCULATION_RUN, admin_codes)
        self.assertNotIn(Perm.CALCULATION_APPROVE, admin_codes)


class PermissionLookupTests(TestCase):
    def test_user_gets_the_union_of_their_roles(self):
        user = make_user()
        assign_roles(user, [RoleCode.ADMIN, RoleCode.ACCOUNTANT])

        codes = get_permission_codes(user)

        self.assertEqual(codes, set(ROLE_PERMISSIONS[RoleCode.ADMIN]) | set(ROLE_PERMISSIONS[RoleCode.ACCOUNTANT]))
        self.assertEqual(get_role_codes(user), [RoleCode.ACCOUNTANT, RoleCode.ADMIN])

    def test_user_without_roles_has_no_permissions(self):
        self.assertEqual(get_permission_codes(make_user()), frozenset())

    def test_inactive_user_has_no_permissions(self):
        user = make_user(status='DISABLED')
        assign_roles(user, [RoleCode.ADMIN])

        self.assertEqual(get_permission_codes(user), frozenset())

    def test_lookup_runs_one_query_per_request(self):
        user = make_user()
        assign_roles(user, [RoleCode.ADMIN])

        with self.assertNumQueries(1):
            get_permission_codes(user)
            get_permission_codes(user)


class AssignRolesCommandTests(TestCase):
    def test_assigns_roles_by_email_in_any_case(self):
        user = make_user(email='someone@example.test')
        out = StringIO()

        call_command('assign_roles', 'SomeOne@Example.test', 'admin', 'ACCOUNTANT', stdout=out)

        self.assertEqual(get_role_codes(user), ['ACCOUNTANT', 'ADMIN'])
        self.assertIn('ACCOUNTANT, ADMIN', out.getvalue())

    def test_unknown_user_or_role_is_an_error(self):
        make_user(email='someone@example.test')
        with self.assertRaisesMessage(CommandError, 'No user'):
            call_command('assign_roles', 'nobody@example.test', 'ADMIN')
        with self.assertRaisesMessage(CommandError, 'SUPERADMIN'):
            call_command('assign_roles', 'someone@example.test', 'SUPERADMIN')


class AssignRolesTests(TestCase):
    def test_assigning_twice_keeps_one_row(self):
        user = make_user()
        assign_roles(user, [RoleCode.ADMIN])
        assign_roles(user, [RoleCode.ADMIN])

        self.assertEqual(UserRole.objects.filter(user=user).count(), 1)

    def test_unknown_role_is_rejected(self):
        with self.assertRaisesMessage(ValueError, 'SUPERADMIN'):
            assign_roles(make_user(), ['SUPERADMIN'])

    def test_database_rejects_duplicate_user_role(self):
        user = make_user()
        role = Role.objects.get(code=RoleCode.ADMIN)
        UserRole.objects.create(user=user, role=role)

        with self.assertRaises(IntegrityError), transaction.atomic():
            UserRole.objects.create(user=user, role=role)
