"""The participants list export: the filtered rows, audited."""
from io import BytesIO

from django.test import TestCase
from openpyxl import load_workbook

from audit.models import AuditEvent
from core.tests.helpers import make_user
from participants.tests.helpers import make_admin, make_participant


class ParticipantExportApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.client.force_login(self.admin)
        self.ivan = make_participant(self.admin, first_name='Иван', last_name='Петров', email='ivan@example.test')
        make_participant(self.admin, first_name='Мария', last_name='Колева')
        make_participant(make_admin(), first_name='Иван', last_name='Чужд')  # another company

    def test_the_filtered_rows(self):
        response = self.client.get('/api/v1/participants/export', {'search': 'Иван'})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response['Content-Disposition'].startswith('attachment; filename="PARTICIPANTS_'))
        sheet = load_workbook(BytesIO(response.content)).active
        header, *data = [[cell.value for cell in row] for row in sheet.iter_rows()]
        self.assertEqual(header[:6], ['Код', 'Име', 'Фамилия', 'Имейл', 'Телефон', 'Статус'])
        self.assertEqual([row[:6] for row in data],
                         [[self.ivan.code, 'Иван', 'Петров', 'ivan@example.test', None, 'Активен']])
        event = AuditEvent.objects.get(action='EXPORT_DOWNLOADED')
        self.assertEqual(event.metadata_json, {'export_type': 'PARTICIPANTS', 'filters': ['search'], 'row_count': 1})

    def test_without_filters_every_participant_of_the_company(self):
        sheet = load_workbook(BytesIO(self.client.get('/api/v1/participants/export').content)).active
        self.assertEqual(sheet.max_row, 3)  # header + 2

    def test_needs_participant_read(self):
        self.client.force_login(make_user(company=self.admin.company))
        self.assertEqual(self.client.get('/api/v1/participants/export').status_code, 403)
