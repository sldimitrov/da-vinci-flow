from django.test import SimpleTestCase


class RequestLoggingMiddlewareTests(SimpleTestCase):
    """Uses /api/v1/health/live, which needs no database."""

    url = '/api/v1/health/live'

    def test_generates_a_request_id_and_returns_it(self):
        response = self.client.get(self.url)

        self.assertRegex(response['X-Request-ID'], r'^req_[0-9a-f]{32}$')

    def test_reuses_a_valid_incoming_request_id(self):
        response = self.client.get(self.url, headers={'X-Request-ID': 'proxy-abc.123'})

        self.assertEqual(response['X-Request-ID'], 'proxy-abc.123')

    def test_replaces_an_unsafe_incoming_request_id(self):
        # Could be used to inject fake lines into logs.
        response = self.client.get(self.url, headers={'X-Request-ID': 'evil\nfake log line'})

        self.assertRegex(response['X-Request-ID'], r'^req_[0-9a-f]{32}$')

    def test_each_request_gets_its_own_id(self):
        first = self.client.get(self.url)['X-Request-ID']
        second = self.client.get(self.url)['X-Request-ID']

        self.assertNotEqual(first, second)

    def test_logs_one_completed_line_with_route_template(self):
        with self.assertLogs('shared.observability.middleware', level='INFO') as logs:
            response = self.client.get(self.url + '?email=someone@example.com')

        [record] = logs.records
        self.assertEqual(record.getMessage(), 'http.request.completed')
        self.assertEqual(record.request_id, response['X-Request-ID'])
        self.assertEqual(record.method, 'GET')
        # The route template, never the raw URL with its query string.
        self.assertEqual(record.route, '/api/v1/health/live')
        self.assertEqual(record.status_code, 200)
        self.assertIsInstance(record.duration_ms, int)

    def test_unknown_url_is_logged_without_a_route(self):
        with self.assertLogs('shared.observability.middleware', level='INFO') as logs:
            self.client.get('/no/such/page/123')

        [record] = logs.records
        self.assertEqual(record.status_code, 404)
        self.assertIsNone(record.route)
