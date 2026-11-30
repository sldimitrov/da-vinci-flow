"""The company's document settings: signatory, title, place of signing (spec 08, added 2026-10-24)."""
from django.test import TestCase

from audit.models import AuditEvent
from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from courses.tests.helpers import make_admin


class CompanyApisTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)

    def patch(self, data):
        return self.client.patch('/api/v1/company', data, content_type='application/json')

    def test_admin_sets_the_signatory(self):
        response = self.patch({'representative_name': 'Демо Представител', 'representative_title': 'Управител',
                               'signing_place': 'Пловдив'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual((body['representative_name'], body['signing_place'], body['can_update']),
                         ('Демо Представител', 'Пловдив', True))
        event = AuditEvent.objects.get(action='COMPANY_UPDATED')
        self.assertNotIn('Демо Представител', str(event.metadata_json))  # field names only

    def test_empty_text_clears_a_value(self):
        self.patch({'signing_place': 'Пловдив'})

        self.assertIsNone(self.patch({'signing_place': ''}).json()['signing_place'])

    def test_trainer_fee_percent_defaults_to_50_and_stays_within_0_100(self):
        self.assertEqual(self.client.get('/api/v1/company').json()['trainer_fee_percent'], '50.00')

        self.assertEqual(self.patch({'trainer_fee_percent': '45'}).json()['trainer_fee_percent'], '45.00')
        self.assertEqual(self.patch({'trainer_fee_percent': '101'}).status_code, 422)
        self.assertEqual(AuditEvent.objects.get(action='COMPANY_UPDATED').metadata_json['changed_fields'],
                         ['trainer_fee_percent'])

    def test_accountant_reads_but_cannot_change(self):
        accountant = make_user(company=self.admin.company)
        assign_roles(accountant, [RoleCode.ACCOUNTANT])
        self.client.force_login(accountant)

        self.assertEqual(self.client.get('/api/v1/company').json()['can_update'], False)
        self.assertEqual(self.patch({'signing_place': 'Пловдив'}).status_code, 403)
