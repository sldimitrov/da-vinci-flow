"""Create a synthetic demo school with courses, participants, payments, trainers and assignments.

    python manage.py seed_demo --email demo@example.test

The password is asked for interactively; for scripts set DEMO_ADMIN_PASSWORD.
The demo company is separate from your own data: sign in as the demo admin to
see it. Runs once per database (audit events cannot be deleted), and only with
DEBUG on.
"""
import getpass
import os

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from demo_data.services.seed import DemoAlreadySeeded, demo_seed


class Command(BaseCommand):
    help = 'Create the synthetic demo company and its data (development only).'

    def add_arguments(self, parser):
        parser.add_argument('--email', default='demo@example.test', help='Login of the demo admin')

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('seed_demo only runs with DEBUG on: it is for development and demos.')
        password = os.environ.get('DEMO_ADMIN_PASSWORD') or self._ask_password()
        try:
            summary = demo_seed(admin_email=options['email'], admin_password=password)
        except DemoAlreadySeeded as exc:
            raise CommandError(exc) from exc
        self.stdout.write(self.style.SUCCESS(
            f'Created "{summary.company.legal_name}": {summary.courses} courses, {summary.participants} '
            f'participants, {summary.enrollments} enrollments, {summary.trainers} trainers, '
            f'{summary.assignments} assignments. Sign in as {summary.admin.email}.'
        ))

    def _ask_password(self):
        password = getpass.getpass('Password for the demo admin: ')
        if password != getpass.getpass('Password (again): '):
            raise CommandError('Passwords do not match.')
        return password
