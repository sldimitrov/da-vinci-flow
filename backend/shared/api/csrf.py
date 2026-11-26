"""JSON response for CSRF failures (instead of Django's HTML error page), so
the frontend gets the same error object as for every other API error."""
from django.http import JsonResponse

from shared.api.exceptions import error_body


def csrf_failure(request, reason=''):
    return JsonResponse(
        error_body('CSRF_FAILED', 'Security token missing or invalid. Reload the page and try again.'),
        status=403,
    )
