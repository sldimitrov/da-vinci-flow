"""ЕГН / ЛНЧ and IBAN on the trainer: required, validated, unique, and never in the audit trail."""
import json

from django.core.exceptions import ValidationError
from django.test import TestCase

from audit.models import AuditEvent
from demo_data.synthetic import synthetic_egn, synthetic_iban
from shared.domain.errors import DomainError
from trainers.domain.identity import group_iban
from trainers.models import Trainer
from trainers.services.assignments import assignment_contract_prepare
from trainers.services.trainers import trainer_create, trainer_update
from trainers.tests.helpers import make_admin, make_calculated, make_trainer

BASE = {'first_name': 'Анна', 'last_name': 'Белчева', 'address': 'ул. Шипка 12'}


class TrainerIdentityCreateTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def create(self, **identity):
        values = {'personal_id_type': 'EGN', 'personal_id': synthetic_egn(700),
                  'payout_iban': synthetic_iban(700), **identity}
        return trainer_create(user=self.user, **BASE, **values)

    def field_error(self, **identity):
        with self.assertRaises(ValidationError) as error:
            self.create(**identity)
        return list(error.exception.message_dict)

    def test_stored_normalised(self):
        egn, iban = synthetic_egn(700), synthetic_iban(700)

        trainer = self.create(personal_id=f' {egn[:5]} {egn[5:]} ', payout_iban=group_iban(iban).lower())

        self.assertEqual((trainer.personal_id, trainer.payout_iban), (egn, iban))

    def test_required_and_validated(self):
        egn = synthetic_egn(700)
        wrong_check_digit = egn[:9] + str((int(egn[9]) + 1) % 10)
        self.assertEqual(self.field_error(personal_id=''), ['personal_id'])
        self.assertEqual(self.field_error(personal_id=wrong_check_digit), ['personal_id'])
        self.assertEqual(self.field_error(payout_iban=''), ['payout_iban'])
        self.assertEqual(self.field_error(payout_iban='BG00TEST96611100000700'), ['payout_iban'])

    def test_the_same_personal_number_twice_is_a_duplicate(self):
        self.create()

        with self.assertRaises(DomainError) as error:
            self.create(payout_iban=synthetic_iban(701))
        self.assertEqual(error.exception.code, 'TRAINER_DUPLICATE')

    def test_never_in_the_audit_trail(self):
        trainer = self.create()
        trainer_update(user=self.user, trainer_id=trainer.id, data={'payout_iban': synthetic_iban(702)})

        stored = json.dumps(list(AuditEvent.objects.values('before_json', 'after_json', 'metadata_json')))
        self.assertNotIn(synthetic_egn(700), stored)
        self.assertNotIn(synthetic_iban(700), stored)
        self.assertNotIn(synthetic_iban(702), stored)
        self.assertIn('payout_iban', stored)  # only the field name, as "changed_fields"


class TrainerIdentityUpdateTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.trainer = make_trainer(self.user)

    def test_empty_values_keep_the_stored_ones(self):
        stored = (self.trainer.personal_id, self.trainer.payout_iban)

        trainer = trainer_update(user=self.user, trainer_id=self.trainer.id,
                                 data={'personal_id': '', 'payout_iban': '', 'phone': '+359880000003'})

        self.assertEqual((trainer.personal_id, trainer.payout_iban), stored)

    def test_a_new_value_is_validated(self):
        with self.assertRaises(ValidationError):
            trainer_update(user=self.user, trainer_id=self.trainer.id, data={'payout_iban': 'BG00TEST'})


class ContractNeedsIdentityTests(TestCase):
    def test_older_trainers_without_identity_cannot_get_a_contract(self):
        user = make_admin()
        assignment = make_calculated(user)
        Trainer.objects.filter(pk=assignment.trainer_id).update(personal_id=None, personal_id_type=None,
                                                                payout_iban=None)

        with self.assertRaises(DomainError) as error:
            assignment_contract_prepare(user=user, assignment_id=assignment.id, payment_due_days=14)
        self.assertEqual((error.exception.code, error.exception.details['missing']),
                         ('CONTRACT_INPUT_INCOMPLETE', ['personal_id', 'payout_iban']))


class PersonalIdMessageTests(TestCase):
    """A refused personal number says why: format, date or check digit."""

    def message_for(self, personal_id):
        with self.assertRaises(ValidationError) as error:
            trainer_create(user=make_admin(), **BASE, personal_id_type='EGN', personal_id=personal_id,
                           payout_iban=synthetic_iban(800))
        return error.exception.message_dict['personal_id'][0]

    def test_each_reason_has_its_own_message(self):
        egn = synthetic_egn(800)
        self.assertIn('10 цифри', self.message_for(egn[:9]))
        self.assertIn('дата на раждане', self.message_for('8013010001'))
        self.assertIn('контролна', self.message_for(egn[:9] + str((int(egn[9]) + 1) % 10)))
