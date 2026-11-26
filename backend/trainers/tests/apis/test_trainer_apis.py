"""HTTP contract of the trainer APIs: status codes, permissions, response shape.

Business rules are tested in tests/services and tests/selectors.
"""
from django.test import TestCase

from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from demo_data.synthetic import synthetic_egn, synthetic_iban
from trainers.domain.identity import group_iban
from trainers.tests.helpers import make_admin, make_trainer


class TrainerApisTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)

    def test_create_then_detail(self):
        egn, iban = synthetic_egn(900), synthetic_iban(900)
        created = self.client.post('/api/v1/trainers', {
            'first_name': 'Георги', 'last_name': 'Иванов', 'address': 'ул. Тестова 1',
            'personal_id_type': 'EGN', 'personal_id': egn, 'payout_iban': group_iban(iban),  # spaces are fine
        }, content_type='application/json')

        self.assertEqual(created.status_code, 201)
        body = created.json()
        self.assertEqual((body['code'], body['allowed_actions'], body['lock_version']), ('TRN-2026-0001', ['update'], 1))
        self.assertEqual((body['personal_id_masked'], body['payout_iban_masked'], body['missing_identity']),
                         (f'******{egn[-4:]}', f'BG** **** **** {iban[-4:]}', []))
        # RESTRICTED: the full values never leave the server through the API.
        self.assertNotIn(egn, created.content.decode())
        self.assertNotIn(iban, created.content.decode())
        detail = self.client.get(f"/api/v1/trainers/{body['id']}")
        self.assertEqual(detail.json(), body)

    def test_create_validation_is_422(self):
        response = self.client.post('/api/v1/trainers', {'first_name': 'Г'}, content_type='application/json')

        self.assertEqual(response.status_code, 422)
        fields = {e['field'] for e in response.json()['error']['field_errors']}
        self.assertEqual(fields, {'last_name', 'address', 'personal_id_type', 'personal_id', 'payout_iban'})

    def test_list_is_paginated_and_filtered(self):
        make_trainer(self.admin, first_name='Анна', last_name='Белчева')
        make_trainer(self.admin)

        body = self.client.get('/api/v1/trainers', {'q': 'анна'}).json()

        self.assertEqual((body['total'], body['has_next']), (1, False))
        self.assertEqual(set(body['items'][0]), {'id', 'code', 'full_name', 'email', 'phone', 'status'})
        self.assertEqual(self.client.get('/api/v1/trainers', {'sort': 'name'}).status_code, 422)

    def test_patch_updates(self):
        trainer = make_trainer(self.admin)

        response = self.client.patch(f'/api/v1/trainers/{trainer.id}', {'address': 'ул. Нова 2'},
                                     content_type='application/json')

        self.assertEqual((response.status_code, response.json()['address']), (200, 'ул. Нова 2'))

    def test_unknown_or_foreign_trainer_is_404(self):
        foreign = make_trainer(make_admin())

        self.assertEqual(self.client.get(f'/api/v1/trainers/{foreign.id}').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/v1/trainers/{foreign.id}', {'address': 'x'},
                                           content_type='application/json').status_code, 404)

    def test_accountant_reads_but_cannot_write(self):
        trainer = make_trainer(self.admin)
        accountant = make_user(company=self.admin.company)
        assign_roles(accountant, [RoleCode.ACCOUNTANT])
        self.client.force_login(accountant)

        self.assertEqual(self.client.get(f'/api/v1/trainers/{trainer.id}').json()['allowed_actions'], [])
        self.assertEqual(self.client.post('/api/v1/trainers', {}, content_type='application/json').status_code, 403)
        self.assertEqual(self.client.patch(f'/api/v1/trainers/{trainer.id}', {},
                                           content_type='application/json').status_code, 403)

    def test_signed_out_is_401_and_unsupported_method_is_405(self):
        trainer = make_trainer(self.admin)

        self.assertEqual(self.client.delete(f'/api/v1/trainers/{trainer.id}').status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.get('/api/v1/trainers').status_code, 401)
