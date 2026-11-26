import datetime

from django.test import TestCase

from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_company, make_user
from courses.services.courses import change_status
from courses.tests.helpers import make_admin, make_course

URL = '/api/v1/courses'


class CourseListTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)

    def test_list_uses_the_standard_envelope(self):
        make_course(self.admin, name='Excel')

        body = self.client.get(URL).json()

        self.assertEqual(set(body), {'items', 'page', 'page_size', 'total', 'has_next'})
        self.assertEqual((body['page'], body['page_size'], body['total'], body['has_next']), (1, 50, 1, False))
        self.assertEqual(body['items'][0]['name'], 'Excel')
        self.assertEqual(body['items'][0]['status'], 'DRAFT')

    def test_only_the_users_company_is_visible(self):
        make_course(self.admin, name='Ours')
        make_course(make_admin(company=make_company()), name='Theirs')

        names = [c['name'] for c in self.client.get(URL).json()['items']]

        self.assertEqual(names, ['Ours'])

    def test_filter_search_sort_and_paging(self):
        make_course(self.admin, name='Python', start_date=datetime.date(2026, 3, 1), end_date=datetime.date(2026, 4, 1))
        excel = make_course(self.admin, name='Excel', start_date=datetime.date(2026, 5, 1), end_date=datetime.date(2026, 6, 1))
        change_status(user=self.admin, course_id=excel.id, action='open')

        self.assertEqual([c['name'] for c in self.client.get(URL, {'status': 'OPEN'}).json()['items']], ['Excel'])
        self.assertEqual([c['name'] for c in self.client.get(URL, {'search': 'pyth'}).json()['items']], ['Python'])
        self.assertEqual([c['name'] for c in self.client.get(URL, {'sort': 'start_date'}).json()['items']],
                         ['Python', 'Excel'])
        page = self.client.get(URL, {'page_size': 1}).json()
        self.assertEqual((len(page['items']), page['has_next']), (1, True))

    def test_requires_login(self):
        self.client.logout()

        self.assertEqual(self.client.get(URL).status_code, 401)


class CourseCreateTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)

    def post(self, **data):
        payload = {'name': 'Excel', 'start_date': '2026-11-02', 'end_date': '2027-02-26', 'currency': 'EUR', **data}
        return self.client.post(URL, payload, content_type='application/json')

    def test_create_returns_the_new_course_with_its_actions(self):
        response = self.post(standard_price='450.00')

        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertEqual(body['code'], 'CRS-2026-0001')
        self.assertEqual(body['standard_price'], '450.00')  # decimal string, never a float
        self.assertEqual(body['allowed_actions'], ['open', 'cancel'])

    def test_validation_errors_are_422_per_field(self):
        response = self.post(end_date='2026-01-01', standard_price='-5', currency='EURO')

        self.assertEqual(response.status_code, 422)
        fields = {e['field'] for e in response.json()['error']['field_errors']}
        self.assertEqual(fields, {'standard_price', 'currency'})  # end_date is checked once fields are valid

    def test_end_before_start_is_422(self):
        response = self.post(end_date='2026-01-01')

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()['error']['field_errors'][0]['field'], 'end_date')

    def test_accountant_can_read_but_not_create(self):
        accountant = make_user(company=self.admin.company)
        assign_roles(accountant, [RoleCode.ACCOUNTANT])
        self.client.force_login(accountant)

        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.post().status_code, 403)


class CourseDetailAndActionTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.course = make_course(self.admin)
        self.url = f'{URL}/{self.course.id}'

    def test_detail(self):
        body = self.client.get(self.url).json()

        self.assertEqual(body['code'], self.course.code)
        self.assertEqual(body['allowed_actions'], ['open', 'cancel'])

    def test_other_companies_course_is_404(self):
        self.client.force_login(make_admin(company=make_company()))

        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.post(f'{self.url}/open').status_code, 404)

    def test_action_returns_updated_course(self):
        response = self.client.post(f'{self.url}/open')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'OPEN')
        self.assertEqual(response.json()['allowed_actions'], ['start', 'cancel'])

    def test_invalid_transition_is_409(self):
        response = self.client.post(f'{self.url}/complete')

        self.assertEqual(response.status_code, 409)
        error = response.json()['error']
        self.assertEqual(error['code'], 'COURSE_INVALID_STATE')
        self.assertEqual(error['details']['current_state'], 'DRAFT')

    def test_cancel_needs_a_reason(self):
        self.assertEqual(self.client.post(f'{self.url}/cancel').status_code, 422)

        response = self.client.post(f'{self.url}/cancel', {'reason': 'Too few participants'},
                                    content_type='application/json')

        self.assertEqual(response.json()['status'], 'CANCELLED')
        self.assertEqual(response.json()['allowed_actions'], ['archive'])

    def test_unknown_action_is_404(self):
        self.assertEqual(self.client.post(f'{self.url}/delete').status_code, 404)
