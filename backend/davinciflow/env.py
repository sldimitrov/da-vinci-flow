"""Reading configuration from environment variables (and backend/.env).

Kept out of settings.py so the parsing rules can be unit-tested without
reloading the settings module.
"""

import os

from django.core.exceptions import ImproperlyConfigured

TRUE_VALUES = ('1', 'true', 'yes', 'on')
FALSE_VALUES = ('0', 'false', 'no', 'off', '')

# Placeholder values from backend/.env.example and Django's startproject key
# prefix. Neither may reach a server.
PLACEHOLDER_SECRET_KEYS = ('change-me',)
INSECURE_SECRET_KEY_PREFIX = 'django-insecure-'
MIN_SECRET_KEY_LENGTH = 50


def env(name, default=None):
    value = os.environ.get(name, default)
    if value is None:
        raise ImproperlyConfigured(
            f'Missing required environment variable {name}. '
            'Copy backend/.env.example to backend/.env and fill it in.'
        )
    return value


def env_bool(name, default):
    """`True`/`False` from an environment variable; anything unrecognised is an error,
    so a typo such as DJANGO_DEBUG=Flase can't silently turn debug mode on or off."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in TRUE_VALUES:
        return True
    if value in FALSE_VALUES:
        return False
    raise ImproperlyConfigured(
        f'Environment variable {name} must be one of {", ".join(TRUE_VALUES + FALSE_VALUES[:-1])}; got {raw!r}.'
    )


def validate_secret_key(secret_key, *, debug):
    """Refuse to start without DEBUG when the secret key is a placeholder or too short.

    The key signs session cookies and CSRF tokens, so a guessable one on a server
    lets anyone forge a login session.
    """
    if debug:
        return
    if (
        secret_key in PLACEHOLDER_SECRET_KEYS
        or secret_key.startswith(INSECURE_SECRET_KEY_PREFIX)
        or len(secret_key) < MIN_SECRET_KEY_LENGTH
    ):
        raise ImproperlyConfigured(
            'DJANGO_SECRET_KEY is a placeholder or shorter than '
            f'{MIN_SECRET_KEY_LENGTH} characters. Generate one with: python -c '
            '"from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"'
        )
