import base64

from django.test import TestCase, override_settings
from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView

from core.tests.helpers import make_user


class ProtectedView(APIView):
    def get(self, request):
        return Response({'user': request.user.get_username()})


# Test-only URLconf so requests go through the full middleware stack
# (sessions, authentication) exactly like a real request.
urlpatterns = [path('protected', ProtectedView.as_view())]


@override_settings(ROOT_URLCONF=__name__)
class ApiAuthenticationTests(TestCase):
    """The API accepts session login only (spec 06 §3.1, AUTH-02)."""

    password = 'correct-horse-battery'

    def setUp(self):
        self.user = make_user(email='alice@example.test', password=self.password)

    def test_http_basic_credentials_are_not_accepted(self):
        token = base64.b64encode(f'alice@example.test:{self.password}'.encode()).decode()

        response = self.client.get('/protected', HTTP_AUTHORIZATION=f'Basic {token}')

        # Valid credentials must still be refused: Basic login would bypass
        # login lockout and login audit events.
        self.assertIn(response.status_code, (401, 403))

    def test_session_login_is_accepted(self):
        self.client.force_login(self.user)

        response = self.client.get('/protected')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'user': 'alice@example.test'})
