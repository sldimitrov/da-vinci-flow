"""Readiness checks behind /api/v1/health/ready (spec 06 §14.3, spec 18 §7).

The API is ready when the database answers and every migration is applied.
No HTTP here: the views in shared/api/views.py turn the result into a response.
"""
import logging

from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor

logger = logging.getLogger(__name__)

OK = 'ok'


def check_database():
    try:
        connection.ensure_connection()
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
    except DatabaseError as exc:
        # Log the error class only: driver messages can contain host names.
        logger.warning('Readiness: database unavailable (%s)', type(exc).__name__)
        return 'unavailable'
    return OK


def check_migrations():
    try:
        executor = MigrationExecutor(connection)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except DatabaseError as exc:
        logger.warning('Readiness: could not read migration state (%s)', type(exc).__name__)
        return 'unknown'
    if pending:
        logger.warning('Readiness: %d migration(s) not applied', len(pending))
        return 'pending'
    return OK


def get_readiness():
    """Return (is_ready, checks), where checks maps each check name to its result."""
    checks = {'database': check_database()}
    # Migration state lives in the database, so it can't be read without it.
    checks['migrations'] = check_migrations() if checks['database'] == OK else 'unknown'
    return all(result == OK for result in checks.values()), checks
