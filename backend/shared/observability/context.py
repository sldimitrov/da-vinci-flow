"""Request-scoped logging context.

The request ID is stored in a context variable, so every log line written
while handling a request can include it, wherever in the code it is logged.
"""
from contextvars import ContextVar

_request_id: ContextVar[str | None] = ContextVar('request_id', default=None)


def get_request_id():
    return _request_id.get()


def set_request_id(request_id):
    """Set the request ID; returns a token for reset_request_id()."""
    return _request_id.set(request_id)


def reset_request_id(token):
    _request_id.reset(token)
