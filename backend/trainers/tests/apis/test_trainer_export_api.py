"""The trainers list export: the filtered rows, masked identifiers, audited."""
from io import BytesIO

from django.test import TestCase
from openpyxl import load_workbook

from audit.models import AuditEvent
from core.tests.helpers import make_user
from trainers.tests.helpers import make_admin, make_trainer


def rows(response):
    sheet = load_workbook(BytesIO(response.content)).active
    return [[cell.value for cell in row] for row in sheet.iter_rows()]


class TrainerExportApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.anna = make_trainer(self.admin, first_name='Анна', last_name='Белчева')
        self.boris = make_trainer(self.admin, first_name='Борис', last_name='Колев')
        make_trainer(make_admin(), first_name='Анна', last_name='Друга')  # another company

    def test_the_filtered_rows_with_masked_identifiers(self):
        response = self.client.get('/api/v1/trainers/export', {'q': 'Анна'})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response['Content-Disposition'].startswith('attachment; filename="TRAINERS_'))
        header, *data = rows(response)
        self.assertEqual(header[:3], ['Код', 'Име', 'Статус'])
        self.assertEqual(len(data), 1)
        code, name, status, *_, id_type, personal_id, iban, _created = data[0]
        self.assertEqual((code, name, status, id_type), (self.anna.code, 'Анна Белчева', 'Активен', 'ЕГН'))
        self.assertEqual(personal_id, f'******{self.anna.personal_id[-4:]}')
        self.assertTrue(iban.startswith('BG** **** **** '))
        cells = ' '.join(str(value) for row in data for value in row)
        self.assertNotIn(self.anna.personal_id, cells)
        self.assertNotIn(self.anna.payout_iban, cells)

    def test_the_download_is_audited_without_the_search_text(self):
        self.client.get('/api/v1/trainers/export', {'q': 'Анна', 'status': 'ACTIVE'})

        event = AuditEvent.objects.get(action='EXPORT_DOWNLOADED')
        self.assertEqual(event.metadata_json, {'export_type': 'TRAINERS', 'filters': ['q', 'status'], 'row_count': 1})
        self.assertNotIn('Анна', str(event.metadata_json))

    def test_needs_trainer_read_and_valid_filters(self):
        self.assertEqual(self.client.get('/api/v1/trainers/export', {'status': 'NOPE'}).status_code, 422)
        self.client.force_login(make_user(company=self.admin.company))
        self.assertEqual(self.client.get('/api/v1/trainers/export').status_code, 403)
