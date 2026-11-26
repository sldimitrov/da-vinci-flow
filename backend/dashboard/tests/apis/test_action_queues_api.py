from django.test import TestCase

from trainers.tests.helpers import make_admin


class ActionQueuesApiTests(TestCase):
    def test_shape_for_an_admin(self):
        self.client.force_login(make_admin())

        body = self.client.get('/api/v1/home/action-queues').json()

        self.assertEqual(set(body), {'as_of', 'enrollments', 'assignments', 'courses'})
        self.assertEqual(body['enrollments'], {'overdue_count': 0, 'overdue_amounts': [], 'draft_count': 0,
                                               'active_count': 0})

    def test_signed_out_is_401(self):
        self.assertEqual(self.client.get('/api/v1/home/action-queues').status_code, 401)
