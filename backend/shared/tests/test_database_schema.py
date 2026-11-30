from django.db import connection
from django.test import TestCase, override_settings

from shared.checks import check_app_schema_exists


def _tables_in(schema):
    with connection.cursor() as cursor:
        cursor.execute(
            'SELECT table_name FROM information_schema.tables WHERE table_schema = %s',
            [schema],
        )
        return {row[0] for row in cursor.fetchall()}


class AppSchemaTests(TestCase):
    """Spec 07 §2.1: every application table, including django_migrations, is in `app`."""

    def test_migrations_create_tables_in_app_schema(self):
        tables = _tables_in('app')

        self.assertIn('django_migrations', tables)
        self.assertIn('companies', tables)
        self.assertIn('users', tables)

    def test_no_tables_in_public_schema(self):
        self.assertEqual(_tables_in('public'), set())


class AppSchemaCheckTests(TestCase):
    def test_passes_when_schema_exists(self):
        self.assertEqual(check_app_schema_exists(None, databases=['default']), [])

    @override_settings(DB_SCHEMA='schema_that_does_not_exist')
    def test_reports_missing_schema_with_a_hint(self):
        [error] = check_app_schema_exists(None, databases=['default'])

        self.assertEqual(error.id, 'shared.E001')
        self.assertIn('01-create-app-schema.sql', error.hint)

    def test_skipped_when_no_database_requested(self):
        # `manage.py check` without --database doesn't touch the database.
        self.assertEqual(check_app_schema_exists(None, databases=None), [])
