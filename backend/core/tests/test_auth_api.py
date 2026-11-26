from datetime import timedelta

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from audit.models import AuditEvent
from core.models import User
from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_company, make_user

PASSWORD = 'Test-password-42'
LOGIN, LOGOUT, ME = '/api/v1/auth/login', '/api/v1/auth/logout', '/api/v1/auth/me'


def actions():
    return list(AuditEvent.objects.order_by('occurred_at').values_list('action', flat=True))


class LoginTests(TestCase):
    def setUp(self):
        self.company = make_company(legal_name='Demo Training EOOD')
        self.user = make_user(company=self.company, email='maria@example.test', password=PASSWORD)
        assign_roles(self.user, [RoleCode.ADMIN])

    def login(self, email='maria@example.test', password=PASSWORD):
        return self.client.post(LOGIN, {'email': email, 'password': password}, content_type='application/json')

    def test_login_returns_me_and_starts_a_session(self):
        response = self.login(email='Maria@Example.TEST')

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body['email'], 'maria@example.test')
        self.assertEqual(body['company'], {'id': str(self.company.id), 'legal_name': 'Demo Training EOOD'})
        self.assertEqual(body['roles'], ['ADMIN'])
        self.assertIn('COURSE_WRITE', body['permissions'])
        self.assertEqual(self.client.get(ME).status_code, 200)
        self.assertEqual(actions(), ['USER_LOGGED_IN'])

    def test_session_cookie_is_http_only_and_lax(self):
        self.login()
        cookie = self.client.cookies['sessionid']

        self.assertTrue(cookie['httponly'])
        self.assertEqual(cookie['samesite'], 'Lax')

    def test_wrong_password_unknown_email_and_disabled_user_look_identical(self):
        make_user(email='disabled@example.test', password=PASSWORD, status=User.Status.DISABLED)

        responses = [
            self.login(password='wrong'),
            self.login(email='nobody@example.test'),
            self.login(email='disabled@example.test'),
        ]

        # No user enumeration (spec 09): same status, code and message every time.
        self.assertEqual({r.status_code for r in responses}, {401})
        self.assertEqual({(r.json()['error']['code'], r.json()['error']['message']) for r in responses},
                         {('INVALID_CREDENTIALS', 'Invalid email or password.')})
        self.assertEqual(self.client.get(ME).status_code, 401)

    def test_failures_for_known_accounts_are_audited(self):
        self.login(password='wrong')

        event = AuditEvent.objects.get()
        self.assertEqual(event.action, 'USER_LOGIN_FAILED')
        self.assertEqual(event.actor_id, self.user.id)
        self.assertEqual(event.ip_address, '127.0.0.1')
        self.assertEqual(event.metadata_json, {'failed_attempts': 1})

    def test_invalid_input_is_422(self):
        response = self.client.post(LOGIN, {'email': 'not-an-email'}, content_type='application/json')

        self.assertEqual(response.status_code, 422)
        fields = {e['field'] for e in response.json()['error']['field_errors']}
        self.assertEqual(fields, {'email', 'password'})


@override_settings(AUTH_LOGIN_MAX_ATTEMPTS=3, AUTH_LOCKOUT_MINUTES=15)
class LockoutTests(TestCase):
    def setUp(self):
        self.user = make_user(email='maria@example.test', password=PASSWORD)

    def login(self, password):
        return self.client.post(LOGIN, {'email': 'maria@example.test', 'password': password},
                                content_type='application/json')

    def test_locks_after_max_attempts_even_for_the_right_password(self):
        for _ in range(3):
            self.login('wrong')

        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.locked_until)
        self.assertEqual(self.login(PASSWORD).status_code, 401)
        self.assertEqual(actions(), ['USER_LOGIN_FAILED', 'USER_LOGIN_FAILED', 'USER_LOCKED_OUT', 'USER_LOGIN_REJECTED'])

    def test_lock_expires(self):
        for _ in range(3):
            self.login('wrong')
        User.objects.filter(pk=self.user.pk).update(locked_until=timezone.now() - timedelta(seconds=1))

        self.assertEqual(self.login(PASSWORD).status_code, 200)

    def test_successful_login_resets_the_counter(self):
        self.login('wrong')
        self.login(PASSWORD)

        self.user.refresh_from_db()
        self.assertEqual(self.user.failed_attempts, 0)


class CsrfTests(TestCase):
    """Real CSRF checks (Django's test client skips them by default)."""

    def setUp(self):
        make_user(email='maria@example.test', password=PASSWORD)
        self.browser = Client(enforce_csrf_checks=True)

    def test_login_without_csrf_token_is_refused_as_json(self):
        response = self.browser.post(LOGIN, {'email': 'maria@example.test', 'password': PASSWORD},
                                     content_type='application/json')

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['error']['code'], 'CSRF_FAILED')

    def test_me_hands_out_the_csrf_cookie_that_login_then_accepts(self):
        self.assertEqual(self.browser.get(ME).status_code, 401)  # not signed in, but sets the cookie
        token = self.browser.cookies['csrftoken'].value

        login = self.browser.post(LOGIN, {'email': 'maria@example.test', 'password': PASSWORD},
                                  content_type='application/json', headers={'X-CSRFToken': token})
        self.assertEqual(login.status_code, 200)

        # Logout needs the (rotated) token too.
        self.assertEqual(self.browser.post(LOGOUT).status_code, 403)
        token = self.browser.cookies['csrftoken'].value
        self.assertEqual(self.browser.post(LOGOUT, headers={'X-CSRFToken': token}).status_code, 204)


class MeAndLogoutTests(TestCase):
    def setUp(self):
        self.user = make_user(email='maria@example.test', password=PASSWORD)

    def test_me_requires_a_session(self):
        response = self.client.get(ME)

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['error']['code'], 'UNAUTHENTICATED')

    def test_logout_ends_the_session_and_is_audited(self):
        self.client.force_login(self.user)

        self.assertEqual(self.client.post(LOGOUT).status_code, 204)
        self.assertEqual(self.client.get(ME).status_code, 401)
        self.assertEqual(actions(), ['USER_LOGGED_OUT'])

    def test_disabled_user_loses_access_immediately(self):
        self.client.force_login(self.user)
        User.objects.filter(pk=self.user.pk).update(status=User.Status.DISABLED)

        self.assertEqual(self.client.get(ME).status_code, 401)
