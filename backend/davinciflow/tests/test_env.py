import os
from unittest import mock

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from davinciflow.env import env_bool, validate_secret_key

STRONG_KEY = 'x' * 50


class EnvBoolTests(SimpleTestCase):
    def test_returns_default_when_unset(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIs(env_bool('FLAG', True), True)
            self.assertIs(env_bool('FLAG', False), False)

    def test_parses_true_values(self):
        for raw in ('1', 'true', 'True', 'YES', 'on', ' true '):
            with self.subTest(raw=raw), mock.patch.dict(os.environ, {'FLAG': raw}):
                self.assertIs(env_bool('FLAG', False), True)

    def test_parses_false_values(self):
        for raw in ('0', 'false', 'False', 'no', 'off', ''):
            with self.subTest(raw=raw), mock.patch.dict(os.environ, {'FLAG': raw}):
                self.assertIs(env_bool('FLAG', True), False)

    def test_rejects_unknown_value(self):
        with mock.patch.dict(os.environ, {'FLAG': 'Flase'}):
            with self.assertRaises(ImproperlyConfigured):
                env_bool('FLAG', False)


class ValidateSecretKeyTests(SimpleTestCase):
    def test_any_key_allowed_in_debug(self):
        validate_secret_key('change-me', debug=True)

    def test_strong_key_allowed_without_debug(self):
        validate_secret_key(STRONG_KEY, debug=False)

    def test_weak_keys_rejected_without_debug(self):
        weak_keys = (
            'change-me',
            'short-key',
            'django-insecure-' + 'x' * 50,
        )
        for key in weak_keys:
            with self.subTest(key=key[:20]), self.assertRaises(ImproperlyConfigured):
                validate_secret_key(key, debug=False)
