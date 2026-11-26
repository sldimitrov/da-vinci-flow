"""HTTP contract of the declaration APIs: status codes, permissions, payload, document."""
from io import BytesIO

from django.test import TestCase
from docx import Document

from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from trainers.tests.helpers import make_admin, make_assignment


def document_text(content: bytes) -> str:
    document = Document(BytesIO(content))
    cells = [cell.text for table in document.tables for row in table.rows for cell in row.cells]
    return '\n'.join([p.text for p in document.paragraphs] + cells)


class DeclarationApisTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.assignment = make_assignment(self.admin)
        self.url = f'/api/v1/trainer-assignments/{self.assignment.id}/insurance-declarations'

    def create(self):
        response = self.client.post(self.url, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        return response.json()

    def patch(self, declaration_id, data):
        return self.client.patch(f'/api/v1/insurance-declarations/{declaration_id}', data,
                                 content_type='application/json')

    def test_fill_confirm_and_download(self):
        workspace = self.create()
        declaration = workspace['declaration']
        self.assertEqual((declaration['status'], len(declaration['months'])), ('DRAFT', 4))
        self.assertEqual(workspace['declaration_actions'], ['update_declaration'])
        self.assertIn('MONTH_INSURED_MISSING', {b['code'] for b in workspace['declaration_blockers']})

        months = [{'period_month': m['period_month'], 'insured_on_other_ground': i == 0,
                   'other_ground_basis': 'трудов договор' if i == 0 else '', 'other_income_known': False if i == 0 else None}
                  for i, m in enumerate(declaration['months'])]
        filled = self.patch(declaration['id'], {'declared_at': '2026-10-20', 'declared_place': 'София',
                                                'self_insured': False, 'months': months})
        self.assertEqual(filled.status_code, 200)
        self.assertEqual(filled.json()['declaration_actions'], ['update_declaration', 'confirm_declaration'])

        confirmed = self.client.post(f"/api/v1/insurance-declarations/{declaration['id']}/confirm")
        self.assertEqual((confirmed.status_code, confirmed.json()['declaration']['status']), (200, 'CONFIRMED'))

        document = self.client.get(f"/api/v1/insurance-declarations/{declaration['id']}/document")
        self.assertEqual(document.status_code, 200)
        text = document_text(document.content)
        self.assertIn('☒ Не съм самоосигуряващо се лице', text)
        # Not asked on screen since 2026-10-29: printed as "Не".
        self.assertIn('☒ Не ми е отпусната пенсия', text)
        self.assertIn('☒ Не декларирам', text)
        self.assertIn('11.2026', text)
        self.assertIn('☒ Да   ☐ Не', text)            # November: insured elsewhere
        self.assertIn('неизвестен', text)               # ... with an unknown income
        self.assertIn('Дата: 20.10.2026      Място: София', text)
        self.assertNotIn('{{', text)

    def test_incomplete_confirm_is_422_with_blockers(self):
        declaration = self.create()['declaration']

        response = self.client.post(f"/api/v1/insurance-declarations/{declaration['id']}/confirm")

        self.assertEqual((response.status_code, response.json()['error']['code']), (422, 'DECLARATION_INCOMPLETE'))

    def test_accountant_confirms_but_does_not_edit(self):
        declaration = self.create()['declaration']
        accountant = make_user(company=self.admin.company)
        assign_roles(accountant, [RoleCode.ACCOUNTANT])
        self.client.force_login(accountant)

        self.assertEqual(self.patch(declaration['id'], {'pensioner': False}).status_code, 403)
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertEqual(self.client.post(f"/api/v1/insurance-declarations/{declaration['id']}/confirm").status_code,
                         422)  # allowed, but still incomplete

    def test_other_company_is_404(self):
        declaration = self.create()['declaration']
        self.client.force_login(make_admin())

        self.assertEqual(self.patch(declaration['id'], {'pensioner': False}).status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/insurance-declarations/{declaration['id']}/document").status_code,
                         404)
