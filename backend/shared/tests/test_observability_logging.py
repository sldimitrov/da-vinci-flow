import io
import json
import logging
import logging.config

from django.test import SimpleTestCase

from shared.observability.config import build_logging_config
from shared.observability.context import reset_request_id, set_request_id


class LoggingConfigTests(SimpleTestCase):
    """Applies the real config to a throwaway logger and checks what gets written."""

    def setUp(self):
        self.stream = io.StringIO()
        self.addCleanup(self._restore_django_logging)

    def _restore_django_logging(self):
        from django.conf import settings
        logging.config.dictConfig(settings.LOGGING)

    def _configure(self, log_format):
        config = build_logging_config(level='INFO', log_format=log_format, service='api', environment='test')
        config['handlers']['default']['stream'] = self.stream
        logging.config.dictConfig(config)
        return logging.getLogger('shared.tests.example')

    def test_json_line_has_spec_fields(self):
        logger = self._configure('json')
        token = set_request_id('req_123')
        try:
            logger.warning('job.retry.scheduled', extra={'attempt': 2})
        finally:
            reset_request_id(token)

        line = json.loads(self.stream.getvalue())
        self.assertEqual(line['level'], 'WARNING')
        self.assertEqual(line['event'], 'job.retry.scheduled')
        self.assertEqual(line['service'], 'api')
        self.assertEqual(line['environment'], 'test')
        self.assertEqual(line['request_id'], 'req_123')
        self.assertEqual(line['logger'], 'shared.tests.example')
        self.assertEqual(line['attempt'], 2)
        self.assertIn('timestamp', line)

    def test_request_id_is_null_outside_a_request(self):
        self._configure('json').info('startup')

        self.assertIsNone(json.loads(self.stream.getvalue())['request_id'])

    def test_sensitive_extra_fields_are_masked(self):
        self._configure('json').info('login.failed', extra={'password': 'hunter2', 'api_token': 'abc'})

        output = self.stream.getvalue()
        self.assertNotIn('hunter2', output)
        self.assertNotIn('abc', output)
        line = json.loads(output)
        self.assertEqual(line['password'], '[REDACTED]')
        self.assertEqual(line['api_token'], '[REDACTED]')

    def test_django_request_object_is_dropped_but_its_request_id_kept(self):
        request = type('Request', (), {'request_id': 'req_from_request', '__repr__': lambda self: '?email=a@b.c'})()
        logger = self._configure('json')

        logger.error('Internal Server Error: /x', extra={'request': request, 'status_code': 500})

        output = self.stream.getvalue()
        self.assertNotIn('email', output)
        line = json.loads(output)
        self.assertEqual(line['request_id'], 'req_from_request')
        self.assertNotIn('request', line)

    def test_console_format_is_readable_text(self):
        self._configure('console').info('startup')

        output = self.stream.getvalue()
        self.assertIn('INFO', output)
        self.assertIn('startup', output)
        self.assertFalse(output.startswith('{'))

    def test_unknown_format_is_rejected(self):
        with self.assertRaises(ValueError):
            build_logging_config(level='INFO', log_format='xml', service='api', environment='test')
