"""Builds Django's LOGGING setting. Reused later by the worker and scheduler,
which only pass a different service name."""

FORMATS = ('json', 'console')


def build_logging_config(*, level, log_format, service, environment):
    if log_format not in FORMATS:
        raise ValueError(f'LOG_FORMAT must be one of {FORMATS}, got {log_format!r}')

    return {
        'version': 1,
        'disable_existing_loggers': False,
        'filters': {
            # Filters sit on the handler, so they apply to every logger
            # (Django's, libraries' and ours), not only the root logger.
            'context': {
                '()': 'shared.observability.filters.ContextFilter',
                'service': service,
                'environment': environment,
            },
            'redact': {'()': 'shared.observability.filters.RedactSensitiveFilter'},
        },
        'formatters': {
            'json': {'()': 'shared.observability.formatters.JsonLogFormatter'},
            'console': {'()': 'shared.observability.formatters.ConsoleLogFormatter'},
        },
        'handlers': {
            'default': {
                'class': 'logging.StreamHandler',
                'formatter': log_format,
                'filters': ['context', 'redact'],
            },
        },
        'root': {'handlers': ['default'], 'level': level},
        'loggers': {
            # Route Django's loggers through our handler instead of its own.
            'django': {'handlers': ['default'], 'level': level, 'propagate': False},
            # These duplicate our http.request.completed line, and their
            # messages contain the raw path. Keep only real errors (5xx).
            'django.server': {'handlers': ['default'], 'level': 'ERROR', 'propagate': False},
            'django.request': {'handlers': ['default'], 'level': 'ERROR', 'propagate': False},
        },
    }
