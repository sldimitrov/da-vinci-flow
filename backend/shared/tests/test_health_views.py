from unittest import mock

from django.test import SimpleTestCase
from django.urls import reverse
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

READINESS = 'shared.api.views.get_readiness'


class LiveViewTests(SimpleTestCase):
    """SimpleTestCase fails any database query, which proves /live never touches the DB."""

    def test_returns_ok_without_login(self):
        response = self.client.get('/api/v1/health/live')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok'})


class ReadyViewTests(SimpleTestCase):
    def test_returns_200_with_checks_when_ready(self):
        checks = {'database': 'ok', 'migrations': 'ok'}
        with mock.patch(READINESS, return_value=(True, checks)):
            response = self.client.get(reverse('health-ready'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'status': 'ok', 'checks': checks})

    def test_returns_503_error_object_when_not_ready(self):
        checks = {'database': 'unavailable', 'migrations': 'unknown'}
        with mock.patch(READINESS, return_value=(False, checks)):
            response = self.client.get(reverse('health-ready'))

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {
                'error': {
                    'code': 'SERVICE_NOT_READY',
                    'message': 'The API is not ready to serve requests.',
                    'details': {'checks': checks},
                    'field_errors': [],
                    # Same ID as the response header, so a reported error can
                    # be found in the logs.
                    'request_id': response['X-Request-ID'],
                }
            },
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
