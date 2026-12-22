"""Set up the academy: company, users, the 17 courses, trainers and their assignments.

    python manage.py bootstrap_academy --file ../private/academy.json --check   # only check the file
    python manage.py bootstrap_academy --file ../private/academy.json           # empty database only
    python manage.py bootstrap_academy --file ../private/academy.json --fresh   # DELETE all data first

--fresh works only with DEBUG on (your own machine). On the server use scripts/reset_db.sh, which makes
a backup and keeps the old database.

The first password of the users is asked for; for scripts set BOOTSTRAP_PASSWORD. `--file -` reads the
file from standard input. The file format is described in academy_setup/domain/setup_file.py.
"""
import getpass
import os
import sys
from pathlib import Path

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from academy_setup.catalog import COURSES
from academy_setup.domain.setup_file import SetupFileError, setup_file_parse
from academy_setup.services.setup import academy_bootstrap
from core.services.bootstrap import BootstrapError
from shared.domain.errors import DomainError


class Command(BaseCommand):
    help = "Create the academy's company, users, courses, trainers and assignments from a private file."

    def add_arguments(self, parser):
        parser.add_argument('--file', required=True, help='The private setup file (JSON), or - for standard input')
        parser.add_argument('--check', action='store_true', help='Only check the file; the database is not touched')
        parser.add_argument('--fresh', action='store_true', help='Delete ALL data first (only with DEBUG on)')
        parser.add_argument('--yes', action='store_true', help='Do not ask for confirmation with --fresh')

    def handle(self, *args, **options):
        if options['fresh'] and not settings.DEBUG:
            raise CommandError('--fresh only runs with DEBUG on. On the server use scripts/reset_db.sh.')
        setup = self._read(options['file'])
        if options['check']:
            assigned = sum(len(t.courses) for t in setup.trainers)
            incomplete = sum(not t.has_identity for t in setup.trainers)
            self.stdout.write(self.style.SUCCESS(
                f'The file is OK: 1 company, {len(setup.users)} users, {len(COURSES)} courses, '
                f'{len(setup.trainers)} trainers ({incomplete} without personal number and IBAN), '
                f'{assigned} assignments. Nothing was saved.'))
            return

        # Everything that can be refused is checked before any data is deleted.
        password = os.environ.get('BOOTSTRAP_PASSWORD') or self._ask_password()
        try:
            validate_password(password)
        except ValidationError as exc:
            raise CommandError(' '.join(exc.messages)) from exc
        if options['fresh']:
            self._delete_everything(confirmed=options['yes'])
        try:
            summary = academy_bootstrap(setup=setup, password=password)
        except (BootstrapError, DomainError, ValidationError) as exc:
            raise CommandError(f'Nothing was created: {exc}') from exc
        self.stdout.write(self.style.SUCCESS(
            f'Created the company, {len(summary.users)} users, {summary.courses} courses, {summary.trainers} trainers '
            f'({summary.incomplete_trainers} without personal number and IBAN) and {summary.assignments} assignments.'))

    def _read(self, name):
        try:
            content = sys.stdin.buffer.read() if name == '-' else Path(name).read_bytes()
        except OSError as exc:
            raise CommandError(f'Cannot read the setup file: {exc.strerror}.') from exc
        try:
            return setup_file_parse(content, course_codes=set(COURSES))
        except SetupFileError as exc:
            raise CommandError('The setup file has problems; nothing was created:\n- ' + '\n- '.join(exc.problems)) from exc

    def _delete_everything(self, *, confirmed):
        database = connection.settings_dict
        if not confirmed:
            self.stdout.write(self.style.WARNING(
                f'This deletes ALL data in database "{database["NAME"]}" on {database["HOST"]}:{database["PORT"]}.'))
            if input('Type "fresh" to continue: ') != 'fresh':
                raise CommandError('Cancelled; nothing was changed.')
        # Audit events can't be deleted row by row (append-only), so the whole schema is recreated.
        schema = connection.ops.quote_name(settings.DB_SCHEMA)
        with connection.cursor() as cursor:
            cursor.execute(f'DROP SCHEMA IF EXISTS {schema} CASCADE')
            cursor.execute(f'CREATE SCHEMA {schema}')
        call_command('migrate', interactive=False, verbosity=0)

    def _ask_password(self):
        password = getpass.getpass('First password for all users: ')
        if password != getpass.getpass('Password (again): '):
            raise CommandError('Passwords do not match.')
        return password
