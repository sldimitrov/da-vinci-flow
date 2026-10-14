from django.test import TestCase

from audit.models import AuditEvent
from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_company, make_user
from participants.tests.helpers import make_admin, make_open_course, make_participant, make_payer


class ParticipantApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)

    def test_create_and_list_with_search(self):
        created = self.client.post('/api/v1/participants', {'first_name': 'Иван', 'last_name': 'Петров',
                                                            'email': 'ivan@example.test'},
                                   content_type='application/json')
        make_participant(self.admin, first_name='Мария', last_name='Георгиева')

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()['code'], 'PRT-2026-0001')
        names = [p['full_name'] for p in self.client.get('/api/v1/participants', {'search': 'петров'}).json()['items']]
        self.assertEqual(names, ['Иван Петров'])

    def test_contact_details_stay_out_of_the_audit_trail(self):
        self.client.post('/api/v1/participants', {'first_name': 'Иван', 'last_name': 'Петров',
                                                  'email': 'ivan@example.test', 'phone': '+359880000001'},
                         content_type='application/json')

        event = AuditEvent.objects.get(action='PARTICIPANT_CREATED')
        self.assertNotIn('email', event.after_json)
        self.assertNotIn('phone', event.after_json)

    def test_only_own_company(self):
        make_participant(make_admin(company=make_company()), first_name='Чужд')

        self.assertEqual(self.client.get('/api/v1/participants').json()['total'], 0)

    def test_accountant_reads_but_cannot_create(self):
        accountant = make_user(company=self.admin.company)
        assign_roles(accountant, [RoleCode.ACCOUNTANT])
        self.client.force_login(accountant)

        self.assertEqual(self.client.get('/api/v1/participants').status_code, 200)
        self.assertEqual(self.client.post('/api/v1/participants', {'first_name': 'A', 'last_name': 'B'},
                                          content_type='application/json').status_code, 403)


class EnrollmentApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.course = make_open_course(self.admin)
        self.participant = make_participant(self.admin)

    def post(self, url, data=None):
        return self.client.post(url, data or {}, content_type='application/json')

    def test_draft_to_active_through_the_api(self):
        parent = make_payer(self.admin)
        response = self.post('/api/v1/enrollments', {'course_id': str(self.course.id),
                                                     'participant_id': str(self.participant.id),
                                                     'payer_mode': 'EXTERNAL', 'payer_id': str(parent.id)})
        self.assertEqual(response.status_code, 201)
        enrollment = response.json()
        self.assertEqual(enrollment['allowed_actions'], ['set_price'])
        self.assertEqual(enrollment['payer']['display_name'], parent.display_name)
        url = f"/api/v1/enrollments/{enrollment['id']}"

        priced = self.post(f'{url}/price', {'list_price': '316.00', 'discount_amount': '16.00'}).json()
        self.assertEqual((priced['list_price'], priced['agreed_price']), ('316.00', '300.00'))
        self.assertEqual(priced['allowed_actions'], ['set_price', 'set_payment_plan'])

        planned = self.post(f'{url}/payment-plan', {'option': 'INSTALLMENTS'})
        self.assertEqual(planned.status_code, 201)
        plan = planned.json()['payment_plan']
        self.assertEqual([i['amount'] for i in plan['installments']], ['75.00', '75.00', '75.00', '75.00'])
        self.assertIn('activate', planned.json()['allowed_actions'])

        active = self.post(f'{url}/activate').json()
        self.assertEqual((active['status'], active['allowed_actions']), ('ACTIVE', []))

        listed = self.client.get('/api/v1/enrollments', {'course_id': str(self.course.id)}).json()
        self.assertEqual([e['code'] for e in listed['items']], [active['code']])

    def test_not_ready_activation_lists_blockers(self):
        enrollment = self.post('/api/v1/enrollments', {'course_id': str(self.course.id),
                                                       'participant_id': str(self.participant.id)}).json()

        response = self.post(f"/api/v1/enrollments/{enrollment['id']}/activate")

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['error']['details']['blockers'], ['PRICE_MISSING', 'PAYMENT_PLAN_MISSING'])

    def test_wrong_installment_total_is_422(self):
        enrollment = self.post('/api/v1/enrollments', {'course_id': str(self.course.id),
                                                       'participant_id': str(self.participant.id)}).json()
        url = f"/api/v1/enrollments/{enrollment['id']}"
        self.post(f'{url}/price', {'list_price': '316.00'})

        response = self.post(f'{url}/payment-plan', {'option': 'INSTALLMENTS', 'installments': [
            {'due_date': '2026-11-02', 'amount': '100.00'}]})

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['error']['code'], 'PLAN_TOTAL_MISMATCH')

    def test_payers_search(self):
        make_payer(self.admin, display_name='Мария Петрова (майка)')
        make_payer(self.admin, display_name='Фирма ООД', type='ORGANIZATION')

        names = [p['display_name'] for p in self.client.get('/api/v1/payers', {'search': 'мария'}).json()['items']]

        self.assertEqual(names, ['Мария Петрова (майка)'])
