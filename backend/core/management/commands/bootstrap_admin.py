"""Create the first company and its first user.

    python manage.py bootstrap_admin --legal-name "Example EOOD" --eik 123456789 \
        --address "Sofia, ..." --currency EUR --email admin@example.com --full-name "Admin User"

The password is asked for interactively. For scripts, set the
BOOTSTRAP_ADMIN_PASSWORD environment variable instead.
"""
import getpass
import os

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from core.services.bootstrap import BootstrapError, bootstrap_admin


class Command(BaseCommand):
    help = 'Create the first company and its first user (runs only on an empty database).'

    def add_arguments(self, parser):
        parser.add_argument('--legal-name', required=True)
        parser.add_argument('--eik', required=True, help='Company registration number (ЕИК)')
        parser.add_argument('--address', required=True, help='Registered address')
        parser.add_argument('--currency', required=True, help='ISO 4217 code, e.g. EUR')
        parser.add_argument('--email', required=True)
        parser.add_argument('--full-name', required=True)

    def handle(self, *args, **options):
        password = os.environ.get('BOOTSTRAP_ADMIN_PASSWORD') or self._ask_password()
        try:
            company, user = bootstrap_admin(
                legal_name=options['legal_name'],
                eik=options['eik'],
                registered_address=options['address'],
                default_currency=options['currency'],
                email=options['email'],
                full_name=options['full_name'],
                password=password,
            )
        except (BootstrapError, ValidationError) as exc:
            raise CommandError(exc) from exc
        self.stdout.write(self.style.SUCCESS(f'Created company "{company}" and user {user}.'))

    def _ask_password(self):
        password = getpass.getpass('Password: ')
        if password != getpass.getpass('Password (again): '):
            raise CommandError('Passwords do not match.')
        return password
