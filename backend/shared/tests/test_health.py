from unittest import mock

from django.db import OperationalError, connections
from django.db.migrations.executor import MigrationExecutor
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView


class LiveTests(SimpleTestCase):
    """SimpleTestCase fails any database query, which proves /live never touches the DB."""

    def test_returns_ok_without_login(self):
        response = self.client.get('/api/v1/health/live')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})


class ReadyTests(TestCase):
    def test_ready_when_database_up_and_migrated(self):
        response = self.client.get(reverse('health-ready'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {'status': 'ok', 'checks': {'database': 'ok', 'migrations': 'ok'}},
        )

    def test_not_ready_when_database_unavailable(self):
        db = connections['default']
        with mock.patch.object(db, 'ensure_connection', side_effect=OperationalError('host=secret')), \
                self.assertLogs('shared.api.health', level='WARNING') as logs:
            response = self.client.get(reverse('health-ready'))

        self.assertEqual(response.status_code, 503)
        error = response.json()['error']
        self.assertEqual(error['code'], 'SERVICE_NOT_READY')
        self.assertEqual(error['details']['checks'], {'database': 'unavailable', 'migrations': 'unknown'})
        # Neither the response nor the log may leak the driver's message.
        self.assertNotIn('secret', response.content.decode())
        self.assertNotIn('secret', ''.join(logs.output))

    def test_not_ready_when_migrations_pending(self):
        with mock.patch.object(MigrationExecutor, 'migration_plan', return_value=[('fake', False)]), \
                self.assertLogs('shared.api.health', level='WARNING'):
            response = self.client.get(reverse('health-ready'))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()['error']['details']['checks'],
            {'database': 'ok', 'migrations': 'pending'},
        )


class DefaultPermissionTests(SimpleTestCase):
    def test_api_views_require_login_unless_they_opt_out(self):
        class PrivateView(APIView):
            def get(self, request):
                return Response({'secret': True})

        response = PrivateView.as_view()(APIRequestFactory().get('/private'))

        # Refused without a session. Mapping this to 401 (spec 06 §6.2) is part
        # of the authentication work; until then DRF answers 403.
        self.assertIn(response.status_code, (401, 403))
