"""POST mark-paid / undo-payment / mark-reported and /compliance/mark-reported: status codes and permissions."""
from django.test import TestCase
from django.utils import timezone

from core.tests.helpers import make_user
from trainers.tests.helpers import make_admin
from trainers.tests.services.test_assignment_payout import make_contracted


class PayoutApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.assignment = make_contracted(self.admin)
        self.url = f'/api/v1/trainer-assignments/{self.assignment.id}'
        self.today = timezone.localdate().isoformat()
        self.client.force_login(self.admin)

    def test_mark_paid_then_reported(self):
        response = self.client.post(f'{self.url}/mark-paid', {'paid_on': self.today}, content_type='application/json')

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body['status'], body['paid_on']), ('PAID', self.today))
        self.assertIn('mark_reported', body['allowed_actions'])
        self.assertIn('undo_payment', body['allowed_actions'])

        reported = self.client.post(f'{self.url}/mark-reported')
        self.assertEqual((reported.status_code, reported.json()['status']), (200, 'REPORTED'))

    def test_undo_needs_a_reason(self):
        self.client.post(f'{self.url}/mark-paid', {'paid_on': self.today}, content_type='application/json')

        self.assertEqual(self.client.post(f'{self.url}/undo-payment', {}, content_type='application/json').status_code,
                         422)
        response = self.client.post(f'{self.url}/undo-payment', {'reason': 'Грешка'}, content_type='application/json')
        self.assertEqual((response.status_code, response.json()['status']), (200, 'CONTRACTED'))

    def test_wrong_state_is_409(self):
        self.assertEqual(self.client.post(f'{self.url}/mark-reported').status_code, 409)

    def test_month_mark_reported(self):
        self.client.post(f'{self.url}/mark-paid', {'paid_on': self.today}, content_type='application/json')

        response = self.client.post('/api/v1/compliance/mark-reported', {'month': self.today[:7]},
                                    content_type='application/json')

        self.assertEqual((response.status_code, response.json()), (200, {'marked_count': 1}))

    def test_permissions(self):
        self.client.force_login(make_user(company=self.admin.company))   # no roles

        self.assertEqual(self.client.post(f'{self.url}/mark-paid', {'paid_on': self.today},
                                          content_type='application/json').status_code, 403)
        self.assertEqual(self.client.post('/api/v1/compliance/mark-reported', {'month': self.today[:7]},
                                          content_type='application/json').status_code, 403)
