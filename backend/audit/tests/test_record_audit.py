import uuid
from decimal import Decimal
from unittest import mock

from django.db import connection, transaction
from django.test import TestCase

from audit.models import ActorType, AuditEvent
from audit.services.record import AuditError, record_audit, snapshot
from core.tests.helpers import make_company, make_user
from shared.observability.context import reset_request_id, set_request_id


class RecordAuditTests(TestCase):
    def setUp(self):
        self.company = make_company()
        self.user = make_user(company=self.company)

    def test_records_who_did_what_to_which_resource(self):
        token = set_request_id('req_test123')
        try:
            event = record_audit(
                actor=self.user,
                action='COMPANY_RENAMED',
                resource=self.company,
                before={'legal_name': 'Old EOOD'},
                after={'legal_name': 'New EOOD'},
                metadata={'reason': 'typo'},
                ip_address='127.0.0.1',
            )
        finally:
            reset_request_id(token)

        event.refresh_from_db()
        self.assertEqual(event.company, self.company)
        self.assertEqual(event.actor_type, ActorType.USER)
        self.assertEqual(event.actor_id, self.user.id)
        self.assertEqual((event.resource_type, event.resource_id), ('Company', self.company.id))
        self.assertEqual(event.request_id, 'req_test123')
        self.assertEqual(event.before_json, {'legal_name': 'Old EOOD'})
        self.assertEqual(event.after_json, {'legal_name': 'New EOOD'})
        self.assertEqual(event.metadata_json, {'reason': 'typo'})
        self.assertEqual(event.ip_address, '127.0.0.1')
        self.assertIsNotNone(event.occurred_at)

    def test_company_falls_back_to_the_actors_company(self):
        event = record_audit(actor=self.user, action='USER_LOGGED_IN', resource=self.user)

        self.assertEqual(event.company, self.company)

    def test_system_job_actor(self):
        job_id = uuid.uuid4()
        event = record_audit(
            actor=None, action='REMINDERS_SENT', resource_type='Course', resource_id=uuid.uuid4(),
            company=self.company, metadata={'job_id': str(job_id)},
        )

        self.assertEqual(event.actor_type, ActorType.SYSTEM_JOB)
        self.assertEqual(event.actor_id, job_id)

    def test_secrets_are_refused(self):
        for field in ('password', 'api_token', 'egn', 'trainer_iban'):
            with self.subTest(field=field), self.assertRaisesMessage(AuditError, field):
                record_audit(actor=self.user, action='USER_UPDATED', resource=self.user, after={field: 'x'})

        self.assertFalse(AuditEvent.objects.exists())

    def test_needs_a_resource_and_a_company(self):
        with self.assertRaisesMessage(AuditError, 'resource'):
            record_audit(actor=self.user, action='SOMETHING')
        with self.assertRaisesMessage(AuditError, 'company'):
            record_audit(actor=None, action='SOMETHING', resource_type='X', resource_id=uuid.uuid4())

    def test_must_run_inside_a_transaction(self):
        # Tests always run inside a transaction, so simulate code outside one.
        with mock.patch.object(connection, 'in_atomic_block', False), \
                self.assertRaisesMessage(AuditError, 'transaction.atomic'):
            record_audit(actor=self.user, action='USER_UPDATED', resource=self.user)

    def test_change_and_audit_event_roll_back_together(self):
        try:
            with transaction.atomic():
                self.company.legal_name = 'Renamed EOOD'
                self.company.save()
                record_audit(actor=self.user, action='COMPANY_RENAMED', resource=self.company)
                raise RuntimeError('something failed after the audit event was written')
        except RuntimeError:
            pass

        self.company.refresh_from_db()
        self.assertNotEqual(self.company.legal_name, 'Renamed EOOD')
        self.assertFalse(AuditEvent.objects.exists())


class SnapshotTests(TestCase):
    def test_returns_json_safe_values_for_allowlisted_fields(self):
        company = make_company(default_currency='EUR')
        company.lock_version = Decimal('1.50')  # any Decimal is stored as a string

        data = snapshot(company, ['id', 'legal_name', 'created_at', 'lock_version'])

        self.assertEqual(data['id'], str(company.id))
        self.assertEqual(data['legal_name'], company.legal_name)
        self.assertEqual(data['created_at'], company.created_at.isoformat())
        self.assertEqual(data['lock_version'], '1.50')

    def test_related_objects_are_stored_as_ids(self):
        user = make_user()

        self.assertEqual(snapshot(user, ['company']), {'company': str(user.company.id)})

    def test_refuses_sensitive_fields(self):
        with self.assertRaisesMessage(AuditError, 'password'):
            snapshot(make_user(), ['email', 'password'])
