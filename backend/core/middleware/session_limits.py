"""Ends sessions that are too old or were revoked (spec 09 §5, spec 07 §4.2).

The idle timeout is Django's own (SESSION_COOKIE_AGE, renewed on every
request). This adds the two rules Django doesn't have:
- absolute lifetime: signed in more than SESSION_MAX_HOURS ago;
- "sign out everywhere": signed in before user.session_valid_after.
Disabled or locked users are already refused by Django's auth backend, which
only accepts active users (AUTH-05).
"""
from datetime import datetime, timedelta, timezone

from django.conf import settings
from django.contrib.auth import logout

from core.services.auth import LOGIN_AT_SESSION_KEY


class SessionLimitsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user is not None and user.is_authenticated and self._expired(request, user):
            logout(request)
        return self.get_response(request)

    def _expired(self, request, user):
        login_at = request.session.get(LOGIN_AT_SESSION_KEY)
        if login_at is None:
            # Session created without our login (e.g. Django admin login form):
            # start the clock now.
            request.session[LOGIN_AT_SESSION_KEY] = datetime.now(timezone.utc).timestamp()
            return False
        signed_in = datetime.fromtimestamp(login_at, tz=timezone.utc)
        if datetime.now(timezone.utc) - signed_in > timedelta(hours=settings.SESSION_MAX_HOURS):
            return True
        return bool(user.session_valid_after and signed_in < user.session_valid_after)
