"""Django system checks for the shared runtime.

Database checks also run at the start of `manage.py migrate`, so a missing
`app` schema gives a clear message instead of PostgreSQL's
"no schema has been selected to create in".
"""
from django.conf import settings
from django.core.checks import Error, Tags, register
from django.db import DatabaseError, connections

SCHEMA_SCRIPT = 'infra/docker/postgres-initdb/01-create-app-schema.sql'


@register(Tags.database)
def check_app_schema_exists(app_configs, databases=None, **kwargs):
    errors = []
    for alias in databases or []:
        try:
            with connections[alias].cursor() as cursor:
                cursor.execute('SELECT 1 FROM pg_namespace WHERE nspname = %s', [settings.DB_SCHEMA])
                exists = cursor.fetchone() is not None
        except DatabaseError:
            # Database unreachable: Django reports that on its own.
            continue
        if not exists:
            errors.append(
                Error(
                    f'PostgreSQL schema "{settings.DB_SCHEMA}" does not exist in database "{alias}".',
                    hint=(
                        f'Create it with {SCHEMA_SCRIPT} (see README, "Start the database"). '
                        'With Docker, reset the database: docker compose down -v && docker compose up -d'
                    ),
                    id='shared.E001',
                )
            )
    return errors
