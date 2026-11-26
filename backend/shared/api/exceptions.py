"""One error format for the whole API.

Every error response looks like:

    {"error": {"code": "...", "message": "...", "details": {...},
               "field_errors": [{"field", "code", "message"}], "request_id": "req_..."}}

Clients branch on `code`, never on `message`.
"""
import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.fields import get_error_detail
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from core.services.auth import record_permission_denied
from shared.domain.errors import DomainError
from shared.observability.context import get_request_id

logger = logging.getLogger(__name__)

# DRF exception → (HTTP status, stable error code). Spec 06 §6.2 status table.
_MAPPING = [
    (exceptions.NotAuthenticated, status.HTTP_401_UNAUTHORIZED, 'UNAUTHENTICATED'),
    (exceptions.AuthenticationFailed, status.HTTP_401_UNAUTHORIZED, 'UNAUTHENTICATED'),
    (exceptions.PermissionDenied, status.HTTP_403_FORBIDDEN, 'FORBIDDEN'),
    (exceptions.NotFound, status.HTTP_404_NOT_FOUND, 'NOT_FOUND'),
    (exceptions.MethodNotAllowed, status.HTTP_405_METHOD_NOT_ALLOWED, 'METHOD_NOT_ALLOWED'),
    (exceptions.NotAcceptable, status.HTTP_406_NOT_ACCEPTABLE, 'NOT_ACCEPTABLE'),
    (exceptions.UnsupportedMediaType, status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, 'UNSUPPORTED_MEDIA_TYPE'),
    (exceptions.Throttled, status.HTTP_429_TOO_MANY_REQUESTS, 'RATE_LIMITED'),
    # Validation errors are 422 in this API, not DRF's default 400.
    (exceptions.ValidationError, status.HTTP_422_UNPROCESSABLE_ENTITY, 'VALIDATION_FAILED'),
    (exceptions.ParseError, status.HTTP_400_BAD_REQUEST, 'MALFORMED_REQUEST'),
]

_MESSAGES = {
    'UNAUTHENTICATED': 'Authentication is required.',
    'FORBIDDEN': 'You do not have permission to perform this action.',
    'NOT_FOUND': 'Not found.',
    'VALIDATION_FAILED': 'Some fields are invalid.',
    'INTERNAL_ERROR': 'An unexpected error occurred.',
}


def error_body(code, message, *, details=None, field_errors=None):
    return {
        'error': {
            'code': code,
            'message': message,
            'details': details or {},
            'field_errors': field_errors or [],
            'request_id': get_request_id(),
        }
    }


def _field_errors(detail, prefix=''):
    """Flatten DRF's nested validation errors into [{field, code, message}]."""
    errors = []
    if isinstance(detail, dict):
        for key, value in detail.items():
            field = f'{prefix}.{key}' if prefix else str(key)
            errors.extend(_field_errors(value, field))
    elif isinstance(detail, list):
        for index, value in enumerate(detail):
            # Lists of plain errors belong to the same field; nested objects get an index.
            errors.extend(_field_errors(value, prefix if not isinstance(value, (dict, list)) else f'{prefix}[{index}]'))
    else:
        errors.append({
            'field': prefix or 'non_field_errors',
            'code': getattr(detail, 'code', 'invalid'),
            'message': str(detail),
        })
    return errors


def exception_handler(exc, context):
    # Business-rule violations from services carry their own code and status.
    if isinstance(exc, DomainError):
        return Response(error_body(exc.code, exc.message, details=exc.details), status=exc.http_status)

    # Django's own Http404 / PermissionDenied / ValidationError (e.g. from a service's
    # full_clean()) become their DRF equivalents (HackSoft styleguide, "Approach 1").
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(get_error_detail(exc))
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        # Unexpected error: log it with the stack trace, never return it.
        logger.exception('api.unhandled_exception')
        return Response(
            error_body('INTERNAL_ERROR', _MESSAGES['INTERNAL_ERROR']),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    for exc_class, http_status, code in _MAPPING:
        if isinstance(exc, exc_class):
            break
    else:
        http_status, code = response.status_code, 'ERROR'

    if isinstance(exc, exceptions.PermissionDenied):
        request = context.get('request')
        reason = 'csrf' if str(getattr(exc, 'detail', '')).startswith('CSRF Failed') else 'missing_permission'
        record_permission_denied(request, reason)

    if isinstance(exc, exceptions.ValidationError):
        body = error_body(code, _MESSAGES[code], field_errors=_field_errors(exc.detail))
    else:
        message = _MESSAGES.get(code) or str(getattr(exc, 'detail', '')) or 'Request failed.'
        body = error_body(code, message)

    response.data = body
    response.status_code = http_status
    return response
