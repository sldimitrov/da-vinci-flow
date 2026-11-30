from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from core.models import User
from core.services.auth import LOGIN_AT_SESSION_KEY
from core.tests.helpers import make_user

PASSWORD = 'Test-password-42'
ME = '/api/v1/auth/me'


class SessionLimitTests(TestCase):
    def setUp(self):
        self.user = make_user(email='maria@example.test', password=PASSWORD)
        self.client.post('/api/v1/auth/login', {'email': 'maria@example.test', 'password': PASSWORD},
                         content_type='application/json')

    def set_login_time(self, when):
        session = self.client.session
        session[LOGIN_AT_SESSION_KEY] = when.timestamp()
        session.save()

    @override_settings(SESSION_MAX_HOURS=10)
    def test_session_ends_after_absolute_lifetime(self):
        self.set_login_time(timezone.now() - timedelta(hours=10, minutes=1))

        self.assertEqual(self.client.get(ME).status_code, 401)

    @override_settings(SESSION_MAX_HOURS=10)
    def test_session_within_lifetime_still_works(self):
        self.set_login_time(timezone.now() - timedelta(hours=9))

        self.assertEqual(self.client.get(ME).status_code, 200)

    def test_sign_out_everywhere(self):
        User.objects.filter(pk=self.user.pk).update(session_valid_after=timezone.now() + timedelta(seconds=1))

        self.assertEqual(self.client.get(ME).status_code, 401)

    def test_password_change_ends_other_sessions(self):
        user = User.objects.get(pk=self.user.pk)
        user.set_password('Another-password-43')
        user.save()

        self.assertEqual(self.client.get(ME).status_code, 401)


class SessionSettingsTests(TestCase):
    def test_idle_timeout_and_renewal(self):
        from django.conf import settings

        self.assertEqual(settings.SESSION_COOKIE_AGE, 60 * 60)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
