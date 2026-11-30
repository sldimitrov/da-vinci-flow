"""Log formats: JSON for collection (spec 18 §5), readable text for local development."""
import logging

from pythonjsonlogger.json import JsonFormatter


class JsonLogFormatter(JsonFormatter):
    """One JSON object per line.

    Field names follow spec 18 §5: timestamp (UTC, ISO 8601), level, service,
    environment, event, request_id, logger, plus any `extra=` fields.
    """

    def __init__(self):
        super().__init__(
            '%(levelname)s %(service)s %(environment)s %(message)s %(request_id)s %(name)s',
            rename_fields={'levelname': 'level', 'message': 'event', 'name': 'logger'},
            timestamp=True,
        )


class ConsoleLogFormatter(logging.Formatter):
    """Human-readable single line for local development."""

    def __init__(self):
        super().__init__('%(asctime)s %(levelname)-8s [%(request_id)s] %(name)s: %(message)s')
