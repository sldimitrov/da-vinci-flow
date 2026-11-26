"""Request ID and request logging middleware (spec 18 §5, M0 §11)."""
import logging
import re
import time
import uuid

from shared.observability.context import reset_request_id, set_request_id

logger = logging.getLogger(__name__)

REQUEST_ID_HEADER = 'X-Request-ID'
# Accept a caller's ID (e.g. from the reverse proxy) only if it looks safe to
# log and echo back; anything else is replaced with a fresh one.
_VALID_REQUEST_ID = re.compile(r'^[A-Za-z0-9._-]{1,128}$')


def _request_id_from(request):
    incoming = request.headers.get(REQUEST_ID_HEADER, '')
    if _VALID_REQUEST_ID.match(incoming):
        return incoming
    return f'req_{uuid.uuid4().hex}'


def _route_template(request):
    """URL pattern, not the raw path, so IDs in URLs never reach the logs (spec 18 §5.1)."""
    match = getattr(request, 'resolver_match', None)
    return f'/{match.route}' if match and match.route else None


class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = _request_id_from(request)
        request.request_id = request_id
        token = set_request_id(request_id)
        started = time.perf_counter()
        try:
            response = self.get_response(request)
            response[REQUEST_ID_HEADER] = request_id
            logger.info(
                'http.request.completed',
                extra={
                    'request_id': request_id,
                    'method': request.method,
                    'route': _route_template(request),
                    'status_code': response.status_code,
                    'duration_ms': round((time.perf_counter() - started) * 1000),
                },
            )
            return response
        finally:
            reset_request_id(token)
