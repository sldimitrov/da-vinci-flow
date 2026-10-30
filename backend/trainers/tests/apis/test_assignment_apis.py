"""HTTP contract of the assignment APIs: status codes, permissions, response shape.

The rules themselves are tested in tests/domain and tests/services.
"""
from io import BytesIO

from django.test import TestCase
from docx import Document

from audit.models import AuditEvent
from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from trainers.tests.helpers import (
    DURING_COURSE,
    make_admin,
    make_assignment,
    make_contract_ready,
    make_course,
    make_trainer,
    on_day,
)


@on_day(DURING_COURSE)
class AssignmentApisTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.trainer = make_trainer(self.admin)
        self.course = make_course(self.admin)

    def post(self, url, data=None):
        return self.client.post(url, data or {}, content_type='application/json')

    def test_whole_flow_through_the_api(self, *_):
        created = self.post('/api/v1/trainer-assignments', {'trainer_id': str(self.trainer.id),
                                                            'course_id': str(self.course.id)})
        self.assertEqual(created.status_code, 201)
        body = created.json()
        self.assertEqual((body['status'], body['contract'], body['allowed_actions']),
                         ('DRAFT', None, ['prepare_contract', 'cancel']))
        url = f"/api/v1/trainer-assignments/{body['id']}"

        prepared = self.post(f'{url}/contracts', {'gross_fee': '1200.00', 'payment_due_days': 14})
        self.assertEqual(prepared.status_code, 201)
        contract = prepared.json()['contract']
        self.assertEqual((contract['status'], contract['gross_fee']), ('DRAFT', '1200.00'))

        signed = self.post(f"/api/v1/contracts/{contract['id']}/sign", {'signed_on': '2026-11-20'})
        self.assertEqual((signed.status_code, signed.json()['status']), (200, 'CONTRACTED'))
        # Regression: stored as midnight Sofia time (the previous day in UTC); the API gives the business day.
        self.assertEqual(signed.json()['contract']['signed_on'], '2026-11-20')
        self.assertEqual(self.post(f'{url}/activate').json()['allowed_actions'], ['complete'])
        completed = self.post(f'{url}/complete').json()
        self.assertEqual((completed['status'], completed['allowed_actions']), ('COMPLETED', []))

        listed = self.client.get('/api/v1/trainer-assignments', {'trainer_id': str(self.trainer.id)}).json()
        self.assertEqual([(a['code'], a['gross_fee']) for a in listed['items']], [(body['code'], '1200.00')])

    def test_errors(self, *_):
        assignment = make_assignment(self.admin, trainer=self.trainer, course=self.course)
        url = f'/api/v1/trainer-assignments/{assignment.id}'

        self.assertEqual(self.post(f'{url}/activate').json()['error']['code'], 'INVALID_STATE')
        self.assertEqual(self.post(f'{url}/cancel', {'reason': ''}).status_code, 422)
        self.assertEqual(self.post(f'{url}/contracts', {'gross_fee': '-1', 'payment_due_days': 14}).status_code, 422)
        duplicate = self.post('/api/v1/trainer-assignments', {'trainer_id': str(self.trainer.id),
                                                              'course_id': str(self.course.id)})
        self.assertEqual((duplicate.status_code, duplicate.json()['error']['code']),
                         (409, 'DUPLICATE_ACTIVE_ASSIGNMENT'))
        foreign = make_assignment(make_admin())
        self.assertEqual(self.client.get(f'/api/v1/trainer-assignments/{foreign.id}').status_code, 404)

    def test_accountant_reads_but_cannot_change(self, *_):
        assignment = make_assignment(self.admin, trainer=self.trainer, course=self.course)
        accountant = make_user(company=self.admin.company)
        assign_roles(accountant, [RoleCode.ACCOUNTANT])
        self.client.force_login(accountant)

        detail = self.client.get(f'/api/v1/trainer-assignments/{assignment.id}')
        self.assertEqual((detail.status_code, detail.json()['allowed_actions']), (200, []))
        self.assertEqual(self.post(f'/api/v1/trainer-assignments/{assignment.id}/cancel',
                                   {'reason': 'x'}).status_code, 403)


class ContractDocumentApiTests(TestCase):
    def test_download_the_filled_contract(self):
        admin = make_admin()
        self.client.force_login(admin)
        assignment, contract = make_contract_ready(admin)

        response = self.client.get(f'/api/v1/contracts/{contract.id}/document')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Disposition'], f'attachment; filename="CONTRACT_{assignment.code}_v1.docx"')
        text = '\n'.join(p.text for p in Document(BytesIO(response.content)).paragraphs)
        self.assertIn(f'№ {contract.contract_number} / __.__.20__ г.', text)  # a draft has no date yet
        self.assertIn('Брутно възнаграждение: 1 200,00 EUR.', text)

    def test_other_company_is_404(self):
        _, contract = make_contract_ready(make_admin())
        self.client.force_login(make_admin())

        self.assertEqual(self.client.get(f'/api/v1/contracts/{contract.id}/document').status_code, 404)


class ContractDocumentIdentityTests(TestCase):
    def test_the_document_has_the_full_identity_and_the_download_is_audited(self):
        admin = make_admin()
        self.client.force_login(admin)
        self.client.patch('/api/v1/company', {'representative_name': 'Демо Представител',
                                              'representative_title': 'Управител', 'signing_place': 'Пловдив'},
                          content_type='application/json')
        assignment, contract = make_contract_ready(admin)

        response = self.client.get(f'/api/v1/contracts/{contract.id}/document')

        document = Document(BytesIO(response.content))
        text = '\n'.join([p.text for p in document.paragraphs]
                         + [c.text for t in document.tables for r in t.rows for c in r.cells])
        trainer = assignment.trainer
        for expected in (trainer.personal_id, 'Демо Представител', 'Длъжност: Управител', 'в Пловдив, между:'):
            self.assertIn(expected, text)
        self.assertIn(' '.join(trainer.payout_iban[i:i + 4] for i in range(0, 22, 4)), text)
        event = AuditEvent.objects.get(action='DOCUMENT_DOWNLOADED')
        self.assertEqual(event.metadata_json['document_type'], 'TRAINER_CONTRACT')
        self.assertNotIn(trainer.personal_id, str(event.metadata_json))
