import uuid

from django.db import DatabaseError, IntegrityError, connection, transaction
from django.test import TestCase

from audit.models import ActorType, AppendOnlyError, AuditEvent
from core.tests.helpers import make_company


def make_event(company, **overrides):
    values = {
        'company': company,
        'actor_type': ActorType.SYSTEM_JOB,
        'action': 'TEST_ACTION',
        'resource_type': 'Test',
        'resource_id': uuid.uuid4(),
    }
    values.update(overrides)
    return AuditEvent.objects.create(**values)


class AppendOnlyTests(TestCase):
    """Audit events can be inserted, never changed or deleted (spec 07 §11.4)."""

    def setUp(self):
        self.event = make_event(make_company())

    def assert_blocked_by_database(self, run):
        with self.assertRaisesMessage(DatabaseError, 'append-only'), transaction.atomic():
            run()

    def test_database_blocks_update_even_with_raw_sql(self):
        def run():
            with connection.cursor() as cursor:
                cursor.execute("UPDATE audit_events SET action = 'TAMPERED' WHERE id = %s", [self.event.id])
        self.assert_blocked_by_database(run)

    def test_database_blocks_delete_even_with_raw_sql(self):
        def run():
            with connection.cursor() as cursor:
                cursor.execute('DELETE FROM audit_events WHERE id = %s', [self.event.id])
        self.assert_blocked_by_database(run)

    def test_database_blocks_bulk_update_and_delete(self):
        # QuerySet.update()/delete() skip the model's save()/delete() methods.
        self.assert_blocked_by_database(lambda: AuditEvent.objects.update(action='TAMPERED'))
        self.assert_blocked_by_database(lambda: AuditEvent.objects.all().delete())

    def test_model_refuses_save_and_delete_of_existing_event(self):
        self.event.action = 'TAMPERED'
        with self.assertRaises(AppendOnlyError):
            self.event.save()
        with self.assertRaises(AppendOnlyError):
            self.event.delete()

        self.assertEqual(AuditEvent.objects.get(pk=self.event.pk).action, 'TEST_ACTION')


class ConstraintTests(TestCase):
    def setUp(self):
        self.company = make_company()

    def test_action_must_be_an_upper_snake_case_code(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_event(self.company, action='course created')

    def test_actor_type_must_be_known(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_event(self.company, actor_type='ROBOT')
