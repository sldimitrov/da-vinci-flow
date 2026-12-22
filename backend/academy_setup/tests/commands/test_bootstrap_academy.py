import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from academy_setup.tests.helpers import setup_bytes
from core.models import Company


class BootstrapAcademyCommandTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / 'academy.json'
        self.file.write_bytes(setup_bytes())

    def run_command(self, *args, password='Test-password-42'):
        out = StringIO()
        with mock.patch.dict(os.environ, {'BOOTSTRAP_PASSWORD': password}):
            call_command('bootstrap_academy', '--file', str(self.file), *args, stdout=out)
        return out.getvalue()

    def test_check_saves_nothing(self):
        self.assertIn('Nothing was saved', self.run_command('--check'))
        self.assertFalse(Company.objects.exists())

    def test_creates_once_and_refuses_the_second_time(self):
        self.assertIn('17 courses', self.run_command())
        with self.assertRaisesMessage(CommandError, 'already exists'):
            self.run_command()
        self.assertEqual(Company.objects.count(), 1)

    def test_weak_password(self):
        with self.assertRaises(CommandError):
            self.run_command(password='123')
        self.assertFalse(Company.objects.exists())

    @override_settings(DEBUG=False)
    def test_fresh_is_refused_outside_debug(self):
        with self.assertRaisesMessage(CommandError, 'reset_db.sh'):
            self.run_command('--fresh', '--yes')

    @override_settings(DEBUG=True)
    def test_bad_file_or_password_never_deletes_data(self):
        with mock.patch('academy_setup.management.commands.bootstrap_academy.Command._delete_everything') as delete:
            with self.assertRaises(CommandError):
                self.run_command('--fresh', '--yes', password='123')
            self.file.write_text('{', encoding='utf-8')
            with self.assertRaises(CommandError):
                self.run_command('--fresh', '--yes')
        delete.assert_not_called()
