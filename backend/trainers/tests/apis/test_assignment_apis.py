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
from trainers.models import TrainerAssignment
from trainers.tests.helpers import (
    DURING_COURSE,
    confirm_declaration,
    make_accountant,
    make_admin,
    make_assignment,
    make_contract_ready,
    make_course,
    make_trainer,
    on_day,
    use_legal_rules,
)


@on_day(DURING_COURSE)
class AssignmentApisTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.trainer = make_trainer(self.admin)
        self.course = make_course(self.admin)
        use_legal_rules(self.admin)

    def post(self, url, data=None):
        return self.client.post(url, data or {}, content_type='application/json')

    def test_whole_flow_through_the_api(self, *_):
        """ADR-0002: run the course, accept, calculate (accountant), then the contract."""
        created = self.post('/api/v1/trainer-assignments', {'trainer_id': str(self.trainer.id),
                                                            'course_id': str(self.course.id)})
        self.assertEqual(created.status_code, 201)
        body = created.json()
        self.assertEqual((body['status'], body['contract'], body['fee_share_percent'], body['allowed_actions']),
                         ('DRAFT', None, '100.00', ['activate', 'update_fee_share', 'cancel']))
        self.assertEqual(body['fee_preview']['suggested_gross'], '0.00')
        url = f"/api/v1/trainer-assignments/{body['id']}"

        self.assertEqual(self.post(f'{url}/activate').json()['status'], 'ACTIVE')
        self.assertEqual(self.post(f'{url}/complete').json()['allowed_actions'],
                         ['update_fee_share', 'start_acceptance'])
        confirm_declaration(self.admin, TrainerAssignment.objects.get(pk=body['id']))

        started = self.post(f'{url}/acceptances')
        self.assertEqual(started.status_code, 201)
        acceptance = started.json()['acceptance']
        self.assertEqual(acceptance['status'], 'DRAFT')
        accepted = self.post(f"/api/v1/acceptances/{acceptance['id']}/finalize",
                             {'result': 'ACCEPTED', 'acceptance_date': '2026-11-30', 'delivered_volume': '24 часа'})
        self.assertEqual((accepted.status_code, accepted.json()['status']), (200, 'ACCEPTED'))

        self.client.force_login(make_accountant(self.admin.company))
        calculated = self.post(f'{url}/calculations', {'gross_override': '1200.00', 'override_reason': 'Уговорка'})
        self.assertEqual(calculated.status_code, 201)
        calculation = calculated.json()['calculation']
        self.assertEqual((calculation['status'], calculation['suggested_gross'], calculation['gross_amount'],
                          calculation['declaration_version']), ('DRAFT', '0.00', '1200.00', 1))
        self.assertIn('approve_calculation', calculated.json()['allowed_actions'])
        # Where each euro goes: the rows come from the backend, the last one is the company's total cost.
        totals = calculation['breakdown']['totals']
        self.assertEqual((totals[0]['key'], totals[0]['amount'], totals[-1]['key']),
                         ('gross', '1200.00', 'employer_total_cost'))
        self.assertEqual(len(calculation['breakdown']['months']), 4)
        self.assertEqual(calculation['net_amount'],
                         next(r['amount'] for r in totals if r['key'] == 'net_amount'))
        preview = calculated.json()['fee_preview']
        self.assertEqual((preview['net_blockers'], preview['net_breakdown']['totals'][0]['amount']), ([], '0.00'))
        approved = self.post(f"/api/v1/calculations/{calculation['id']}/approve").json()
        self.assertEqual((approved['status'], approved['fee_preview']), ('CALCULATED', None))

        self.client.force_login(self.admin)
        prepared = self.post(f'{url}/contracts', {'payment_due_days': 14})
        self.assertEqual(prepared.status_code, 201)
        contract = prepared.json()['contract']
        self.assertEqual((contract['status'], contract['gross_fee']), ('DRAFT', '1200.00'))

        signed = self.post(f"/api/v1/contracts/{contract['id']}/sign", {'signed_on': '2026-11-20'})
        self.assertEqual((signed.status_code, signed.json()['status']), (200, 'CONTRACTED'))
        # Regression: stored as midnight Sofia time (the previous day in UTC); the API gives the business day.
        self.assertEqual(signed.json()['contract']['signed_on'], '2026-11-20')

        listed = self.client.get('/api/v1/trainer-assignments', {'trainer_id': str(self.trainer.id)}).json()
        self.assertEqual([(a['code'], a['gross_fee']) for a in listed['items']], [(body['code'], '1200.00')])

    def test_fee_share_update(self, *_):
        assignment = make_assignment(self.admin, trainer=self.trainer, course=self.course)
        url = f'/api/v1/trainer-assignments/{assignment.id}'

        updated = self.client.patch(url, {'fee_share_percent': '70'}, content_type='application/json')

        self.assertEqual((updated.status_code, updated.json()['fee_share_percent'],
                          updated.json()['fee_preview']['course_shares_total']), (200, '70.00', '70.00'))
        self.assertEqual(self.client.patch(url, {'fee_share_percent': '0'},
                                           content_type='application/json').status_code, 422)

    def test_errors(self, *_):
        assignment = make_assignment(self.admin, trainer=self.trainer, course=self.course)
        url = f'/api/v1/trainer-assignments/{assignment.id}'

        self.assertEqual(self.post(f'{url}/complete').json()['error']['code'], 'INVALID_STATE')
        self.assertEqual(self.post(f'{url}/cancel', {'reason': ''}).status_code, 422)
        self.assertEqual(self.post(f'{url}/contracts', {'payment_due_days': 14}).json()['error']['code'],
                         'INVALID_STATE')
        self.assertEqual(self.post(f'{url}/acceptances').json()['error']['code'], 'INVALID_STATE')
        self.assertEqual(self.post(f'{url}/calculations').status_code, 403)  # the accountant calculates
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

class AcceptanceDocumentApiTests(TestCase):
    def test_download_the_protocol_with_the_result_and_the_approved_fee(self):
        admin = make_admin()
        self.client.force_login(admin)
        assignment, _ = make_contract_ready(admin)
        acceptance = assignment.acceptances.get()

        response = self.client.get(f'/api/v1/acceptances/{acceptance.id}/document')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Disposition'],
                         f'attachment; filename="PROTOCOL_{assignment.code}_v1.docx"')
        document = Document(BytesIO(response.content))
        text = '\n'.join([p.text for p in document.paragraphs]
                         + [c.text for t in document.tables for r in t.rows for c in r.cells])
        for expected in (f'№ {assignment.code}-П1 / 01.03.2027 г.', '☒ Работата е изпълнена в договорения обем',
                         '☐ Работата не се приема', '24 учебни часа', '1 200,00 EUR', assignment.trainer.personal_id):
            self.assertIn(expected, text)
        self.assertEqual(AuditEvent.objects.get(action='DOCUMENT_DOWNLOADED').metadata_json['document_type'],
                         'ACCEPTANCE_PROTOCOL')

    def test_other_company_is_404(self):
        assignment, _ = make_contract_ready(make_admin())
        self.client.force_login(make_admin())

        response = self.client.get(f'/api/v1/acceptances/{assignment.acceptances.get().id}/document')
        self.assertEqual(response.status_code, 404)
