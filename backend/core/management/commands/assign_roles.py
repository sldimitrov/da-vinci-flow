"""Give an existing user one or more roles.

    python manage.py assign_roles admin@example.test ADMIN ACCOUNTANT
"""
from django.core.management.base import BaseCommand, CommandError

from core.managers import normalize_email
from core.models import User
from core.selectors.rbac import get_role_codes
from core.services.rbac import assign_roles


class Command(BaseCommand):
    help = 'Assign roles (e.g. ADMIN, ACCOUNTANT) to an existing user.'

    def add_arguments(self, parser):
        parser.add_argument('email')
        parser.add_argument('roles', nargs='+', help='Role codes, e.g. ADMIN ACCOUNTANT')

    def handle(self, *args, **options):
        try:
            user = User.objects.get(email=normalize_email(options['email']))
        except User.DoesNotExist as exc:
            raise CommandError(f'No user with email {options["email"]}.') from exc
        try:
            assign_roles(user, [code.upper() for code in options['roles']])
        except ValueError as exc:
            raise CommandError(exc) from exc
        self.stdout.write(self.style.SUCCESS(f'{user} now has roles: {", ".join(get_role_codes(user))}'))
