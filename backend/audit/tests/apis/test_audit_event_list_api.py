"""GET /audit-events: company-scoped, filtered, read-only, AUDIT_READ."""
import uuid

from django.test import TestCase

from audit.models import AuditEvent
from audit.services.record import record_audit
from core.tests.helpers import make_user
from courses.tests.helpers import make_admin

URL = '/api/v1/audit-events'


class AuditEventListApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.company = self.admin.company
        self.resource_id = uuid.uuid4()
        record_audit(actor=self.admin, action='DOCUMENT_DOWNLOADED', resource_type='TrainerContract',
                     resource_id=self.resource_id, company=self.company, metadata={'document_type': 'TRAINER_CONTRACT'})
        record_audit(actor=self.admin, action='EXPORT_DOWNLOADED', resource_type='Company',
                     resource_id=self.company.pk, company=self.company, metadata={'export_type': 'TRAINERS'})
        other = make_admin()
        record_audit(actor=other, action='DOCUMENT_DOWNLOADED', resource_type='TrainerContract',
                     resource_id=uuid.uuid4(), company=other.company)
        self.client.force_login(self.admin)

    def _own_count(self):
        return AuditEvent.objects.filter(company=self.company).count()

    def test_lists_only_the_company_newest_first_with_the_actor_name(self):
        body = self.client.get(URL).json()

        self.assertEqual(body['total'], self._own_count())
        first = body['items'][0]
        self.assertEqual((first['action'], first['actor_name']), ('EXPORT_DOWNLOADED', self.admin.full_name))
        self.assertEqual(first['metadata_json'], {'export_type': 'TRAINERS'})

    def test_filters_by_actions_and_resource(self):
        body = self.client.get(URL, {'action': 'document_downloaded, EXPORT_DOWNLOADED'}).json()
        self.assertEqual([e['action'] for e in body['items']], ['EXPORT_DOWNLOADED', 'DOCUMENT_DOWNLOADED'])

        body = self.client.get(URL, {'resource_id': str(self.resource_id)}).json()
        self.assertEqual([e['resource_type'] for e in body['items']], ['TrainerContract'])

    def test_filters_by_date(self):
        self.assertEqual(self.client.get(URL, {'date_to': '2000-01-01'}).json()['total'], 0)
        self.assertEqual(self.client.get(URL, {'date_from': '2000-01-01'}).json()['total'], self._own_count())
        self.assertEqual(self.client.get(URL, {'date_from': '2026-02-01', 'date_to': '2026-01-01'}).status_code, 422)

    def test_needs_audit_read(self):
        self.client.force_login(make_user(company=self.company))
        self.assertEqual(self.client.get(URL).status_code, 403)

    def test_read_only(self):
        self.assertEqual(self.client.post(URL, {}).status_code, 405)
