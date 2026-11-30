"""HTTP contract of the legal rule set APIs: permissions and actions."""
from django.test import TestCase

from core.tests.helpers import make_user
from courses.tests.helpers import make_admin
from legal.models import LegalRuleSet
from trainers.tests.helpers import make_accountant


class RuleSetApisTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.accountant = make_accountant(self.admin.company)
        self.august = LegalRuleSet.objects.get(code='BG-CIVIL-2026-08')
        self.url = f'/api/v1/legal-rule-sets/{self.august.id}'

    def test_admin_edits_the_draft_and_the_accountant_activates(self):
        self.client.force_login(self.admin)
        detail = self.client.get(self.url).json()
        self.assertEqual(detail['allowed_actions'], ['update'])
        self.assertEqual(detail['parameters']['components'][0]['person_rate'], '0.0658')
        changed = self.client.patch(self.url, {'parameters': {**detail['parameters'], 'advance_tax_rate': '0.11'}},
                                    content_type='application/json')
        self.assertEqual((changed.status_code, changed.json()['parameters']['advance_tax_rate']), (200, '0.11'))
        self.assertEqual(self.client.post(f'{self.url}/activate').status_code, 403)

        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(self.url).json()['allowed_actions'], ['activate'])
        activated = self.client.post(f'{self.url}/activate')
        self.assertEqual((activated.status_code, activated.json()['status']), (200, 'ACTIVE'))
        self.assertEqual(self.client.patch(self.url, {'source_notes': 'x'},
                                           content_type='application/json').status_code, 403)

        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(self.url).json()['allowed_actions'], ['new_version'])
        draft = self.client.post(f'{self.url}/new-version')
        self.assertEqual((draft.status_code, draft.json()['version_no'], draft.json()['status']), (201, 2, 'DRAFT'))

    def test_list_and_read_need_report_view(self):
        self.client.force_login(self.accountant)
        codes = [r['code'] for r in self.client.get('/api/v1/legal-rule-sets').json()]
        self.assertEqual(codes, ['BG-CIVIL-2026-08', 'BG-CIVIL-2026-01'])

        self.client.force_login(make_user(company=self.admin.company))
        self.assertEqual(self.client.get('/api/v1/legal-rule-sets').status_code, 403)
