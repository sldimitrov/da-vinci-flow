"""Health endpoints (spec 06 §14.3, spec 08, spec 18 §7).

- /api/v1/health/live: the process is running. Never touches the database.
- /api/v1/health/ready: the API can serve requests: the database answers and
  all migrations are applied. Returns 503 otherwise.

Both are unauthenticated. Restricting them to the internal network/VPN happens
in front of the application (reverse proxy), not here.
"""
import logging

from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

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


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class LiveView(HealthView):
    def get(self, request):
        return Response({'status': OK})


class ReadyView(HealthView):
    def get(self, request):
        checks = {'database': check_database()}
        checks['migrations'] = check_migrations() if checks['database'] == OK else 'unknown'

        if all(result == OK for result in checks.values()):
            return Response({'status': OK, 'checks': checks})

        # Error object from spec 06 §6.2. request_id is added once the
        # request ID middleware exists (#27).
        return Response(
            {
                'error': {
                    'code': 'SERVICE_NOT_READY',
                    'message': 'The API is not ready to serve requests.',
                    'details': {'checks': checks},
                    'field_errors': [],
                }
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
