from unittest import mock

from django.db import OperationalError, connections
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase

from shared.services.health import get_readiness


class GetReadinessTests(TestCase):
    def test_ready_when_database_up_and_migrated(self):
        self.assertEqual(get_readiness(), (True, {'database': 'ok', 'migrations': 'ok'}))

    def test_not_ready_when_database_unavailable(self):
        db = connections['default']
        with mock.patch.object(db, 'ensure_connection', side_effect=OperationalError('host=secret')), \
                self.assertLogs('shared.services.health', level='WARNING') as logs:
            is_ready, checks = get_readiness()

        self.assertFalse(is_ready)
        # Migration state can't be read without the database.
        self.assertEqual(checks, {'database': 'unavailable', 'migrations': 'unknown'})
        # The driver's message (which can contain host names) must not be logged.
        self.assertNotIn('secret', ''.join(logs.output))

    def test_not_ready_when_migrations_pending(self):
        with mock.patch.object(MigrationExecutor, 'migration_plan', return_value=[('fake', False)]), \
                self.assertLogs('shared.services.health', level='WARNING'):
            is_ready, checks = get_readiness()

        self.assertFalse(is_ready)
        self.assertEqual(checks, {'database': 'ok', 'migrations': 'pending'})
