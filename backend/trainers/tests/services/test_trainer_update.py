from django.test import TestCase

from audit.models import AuditEvent
from shared.domain.errors import DomainError
from trainers.services.trainers import trainer_update
from trainers.tests.helpers import make_admin, make_trainer


class TrainerUpdateTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.trainer = make_trainer(self.user)

    def test_changes_only_the_given_fields(self):
        trainer = trainer_update(user=self.user, trainer_id=self.trainer.id,
                                 data={'last_name': 'Стоянов', 'phone': '+359880000002'})

        self.assertEqual((trainer.first_name, trainer.last_name, trainer.phone), ('Георги', 'Стоянов', '+359880000002'))
        self.assertEqual((trainer.lock_version, trainer.updated_by), (2, self.user))
        event = AuditEvent.objects.get(action='TRAINER_UPDATED')
        self.assertEqual(event.metadata_json['changed_fields'], ['last_name', 'phone'])
        self.assertEqual((event.before_json['last_name'], event.after_json['last_name']), ('Иванов', 'Стоянов'))
        self.assertNotIn('phone', event.after_json)

    def test_no_change_no_audit(self):
        trainer = trainer_update(user=self.user, trainer_id=self.trainer.id, data={'first_name': 'Георги'})

        self.assertEqual(trainer.lock_version, 1)
        self.assertFalse(AuditEvent.objects.filter(action='TRAINER_UPDATED').exists())

    def test_status_and_code_cannot_be_changed_here(self):
        trainer = trainer_update(user=self.user, trainer_id=self.trainer.id,
                                 data={'status': 'ARCHIVED', 'code': 'X'})

        self.assertEqual((trainer.status, trainer.code), ('ACTIVE', 'TRN-2026-0001'))

    def test_other_company_is_not_found(self):
        with self.assertRaises(DomainError) as error:
            trainer_update(user=make_admin(), trainer_id=self.trainer.id, data={'last_name': 'X'})
        self.assertEqual(error.exception.http_status, 404)
