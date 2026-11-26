"""Logging filters attached to every handler (see config.py)."""
import logging

from shared.observability.context import get_request_id

# Field names whose values must never appear in logs (spec 18 §5.1).
SENSITIVE_KEYS = ('password', 'secret', 'token', 'authorization', 'cookie', 'session', 'api_key')
MASK = '[REDACTED]'

# Attributes every LogRecord has; anything else was passed via `extra=`.
_STANDARD_ATTRS = set(vars(logging.LogRecord('', 0, '', 0, '', None, None))) | {'message', 'asctime'}


class ContextFilter(logging.Filter):
    """Adds service, environment and the current request ID to every record."""

    def __init__(self, service, environment):
        super().__init__()
        self.service = service
        self.environment = environment

    def filter(self, record):
        record.service = self.service
        record.environment = self.environment
        # Django's own request logs attach the whole request object. It would be
        # written out as text including the raw URL and query string (which can
        # hold personal data), so drop it and keep only its request ID. Those
        # lines are written after our middleware has finished, so the ID can't
        # come from the context variable there.
        request = vars(record).pop('request', None)
        if not getattr(record, 'request_id', None):
            record.request_id = getattr(request, 'request_id', None) or get_request_id()
        return True


class RedactSensitiveFilter(logging.Filter):
    """Masks values of extra fields whose name looks sensitive, e.g. extra={'password': ...}."""

    def filter(self, record):
        for key in vars(record).keys() - _STANDARD_ATTRS:
            if any(word in key.lower() for word in SENSITIVE_KEYS):
                setattr(record, key, MASK)
        return True
