"""Signing in and out (spec 06 §3, spec 09 §5).

- One generic failure for unknown email, wrong password, locked or disabled
  account, so the response never reveals which emails have accounts.
- AUTH_LOGIN_MAX_ATTEMPTS wrong passwords in a row lock the account for
  AUTH_LOCKOUT_MINUTES (ADR-0001 decisions; spec 09 "rate limit").
- Every outcome for a known account is audited (AUTH-06). Attempts for unknown
  emails can't be (an audit event needs a company), so they go to the log.
"""
import logging
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit
from core.managers import normalize_email
from core.models import User

logger = logging.getLogger(__name__)

# Session key holding when the user signed in (for the absolute lifetime).
LOGIN_AT_SESSION_KEY = 'login_at'


@dataclass(frozen=True)
class LoginResult:
    user: User | None

    @property
    def ok(self):
        return self.user is not None


def client_ip(request):
    # REMOTE_ADDR only. Behind the future reverse proxy this becomes the proxy's
    # address; trusting X-Forwarded-For needs explicit proxy configuration.
    return request.META.get('REMOTE_ADDR') or None


def login(request, email, password):
    """Try to sign in. Returns LoginResult; .ok is False for any kind of failure."""
    now = timezone.now()
    ip = client_ip(request)

    with transaction.atomic():
        user = User.objects.select_for_update().filter(email=normalize_email(email)).first()

        if user is None:
            # Hash anyway, so an unknown email takes as long as a wrong password.
            User().set_password(password)
            logger.warning('auth.login_failed', extra={'reason': 'unknown_email'})
            return LoginResult(None)

        def audit(action, **metadata):
            record_audit(actor=user, action=action, resource=user, metadata=metadata or None, ip_address=ip)

        if user.status != User.Status.ACTIVE:
            audit('USER_LOGIN_REJECTED', reason=f'status_{user.status.lower()}')
            return LoginResult(None)

        if user.locked_until and user.locked_until > now:
            audit('USER_LOGIN_REJECTED', reason='temporarily_locked')
            return LoginResult(None)

        if not user.check_password(password):
            user.failed_attempts += 1
            if user.failed_attempts >= settings.AUTH_LOGIN_MAX_ATTEMPTS:
                user.locked_until = now + timedelta(minutes=settings.AUTH_LOCKOUT_MINUTES)
                user.failed_attempts = 0
                user.save(update_fields=['failed_attempts', 'locked_until', 'updated_at'])
                audit('USER_LOCKED_OUT', locked_until=user.locked_until.isoformat())
            else:
                user.save(update_fields=['failed_attempts', 'updated_at'])
                audit('USER_LOGIN_FAILED', failed_attempts=user.failed_attempts)
            return LoginResult(None)

        user.failed_attempts = 0
        user.locked_until = None
        user.save(update_fields=['failed_attempts', 'locked_until', 'updated_at'])
        # Rotates the session key (prevents session fixation) and sets last_login.
        django_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        request.session[LOGIN_AT_SESSION_KEY] = now.timestamp()
        audit('USER_LOGGED_IN')
        return LoginResult(user)


def record_permission_denied(request, reason):
    """Audit a signed-in user being refused (AUTH-06). Anonymous requests aren't
    audited: there is no user or company to attach them to."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return
    match = getattr(request, 'resolver_match', None)
    with transaction.atomic():
        record_audit(
            actor=user,
            action='PERMISSION_DENIED',
            resource=user,
            metadata={'method': request.method, 'route': f'/{match.route}' if match else None, 'reason': reason},
            ip_address=client_ip(request),
        )


def logout(request):
    """End the current session on the server (AUTH-04)."""
    user = request.user
    with transaction.atomic():
        if user.is_authenticated:
            record_audit(actor=user, action='USER_LOGGED_OUT', resource=user, ip_address=client_ip(request))
        django_logout(request)
