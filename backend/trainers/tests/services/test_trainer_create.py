from django.core.exceptions import ValidationError
from django.test import TestCase

from audit.models import AuditEvent
from trainers.tests.helpers import make_admin, make_trainer


class TrainerCreateTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def test_creates_an_active_trainer_with_a_code(self):
        trainer = make_trainer(self.user, middle_name='  Петров ', email='')

        self.assertEqual((trainer.code, trainer.status, trainer.company), ('TRN-2026-0001', 'ACTIVE', self.user.company))
        self.assertEqual(trainer.full_name, 'Георги Петров Иванов')
        self.assertIsNone(trainer.email)  # empty optional values are stored as NULL

    def test_codes_count_up_per_company(self):
        make_trainer(self.user)

        self.assertEqual(make_trainer(self.user).code, 'TRN-2026-0002')
        self.assertEqual(make_trainer(make_admin()).code, 'TRN-2026-0001')

    def test_audit_keeps_personal_data_out(self):
        make_trainer(self.user, email='g.ivanov@example.test', phone='+359880000001')

        event = AuditEvent.objects.get(action='TRAINER_CREATED')
        self.assertEqual(set(event.after_json), {'code', 'first_name', 'middle_name', 'last_name', 'status'})

    def test_address_is_required(self):
        with self.assertRaises(ValidationError):
            make_trainer(self.user, address='   ')
