from decimal import Decimal

from django.test import TestCase

from trainers.selectors.assignments import assignment_list
from trainers.tests.helpers import (
    make_admin,
    make_assignment,
    make_calculated,
    make_contract_ready,
    make_course,
    make_trainer,
)


class AssignmentListTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.trainer = make_trainer(self.user)
        self.course = make_course(self.user)
        self.with_contract, _ = make_contract_ready(self.user, trainer=self.trainer)
        self.draft = make_assignment(self.user, course=self.course)
        make_assignment(make_admin())  # another company

    def codes(self, **filters):
        return {a.code for a in assignment_list(user=self.user, filters=filters)}

    def test_own_company_with_the_latest_fee(self):
        rows = {a.code: a for a in assignment_list(user=self.user)}

        self.assertEqual(set(rows), {self.with_contract.code, self.draft.code})
        self.assertEqual((rows[self.with_contract.code].gross_fee, rows[self.with_contract.code].fee_currency),
                         (Decimal('1200.00'), 'EUR'))
        self.assertIsNone(rows[self.draft.code].gross_fee)

    def test_the_approved_fee_shows_before_the_contract(self):
        calculated = make_calculated(self.user, gross_override=Decimal('900.00'))

        row = next(a for a in assignment_list(user=self.user) if a.code == calculated.code)

        self.assertEqual((row.gross_fee, row.fee_currency), (Decimal('900.00'), 'EUR'))

    def test_filters(self):
        self.assertEqual(self.codes(trainer_id=self.trainer.id), {self.with_contract.code})
        self.assertEqual(self.codes(course_id=self.course.id), {self.draft.code})
        self.assertEqual(self.codes(status='CONTRACT_READY'), {self.with_contract.code})
