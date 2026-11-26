import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from core.rbac import Perm
from trainers.domain.declaration_rules import (
    DeclarationAnswers,
    MonthAnswers,
    confirm_blockers,
    declaration_actions,
    service_months,
)

D = datetime.date
ANSWERED = DeclarationAnswers(declared_at=D(2026, 10, 20), self_insured=False)


class ServiceMonthsTests(SimpleTestCase):
    def test_spec_examples(self):  # spec 03 §8.1
        self.assertEqual(service_months(D(2026, 10, 15), D(2027, 1, 20)),
                         [D(2026, 10, 1), D(2026, 11, 1), D(2026, 12, 1), D(2027, 1, 1)])
        self.assertEqual(service_months(D(2026, 1, 1), D(2026, 4, 30)),
                         [D(2026, 1, 1), D(2026, 2, 1), D(2026, 3, 1), D(2026, 4, 1)])

    def test_a_single_month(self):
        self.assertEqual(service_months(D(2026, 2, 3), D(2026, 2, 27)), [D(2026, 2, 1)])


class ConfirmBlockersTests(SimpleTestCase):
    def codes(self, answers, months):
        return [(b.code, b.month) for b in confirm_blockers(answers, months)]

    def test_nothing_answered(self):
        months = [MonthAnswers(D(2026, 10, 1), None, None, None)]

        self.assertEqual(self.codes(DeclarationAnswers(None, None), months), [
            ('DECLARED_AT_MISSING', None), ('SELF_INSURED_MISSING', None),
            ('MONTH_INSURED_MISSING', D(2026, 10, 1)),
        ])

    def test_insured_elsewhere_needs_the_income_or_an_explicit_unknown(self):
        october, november, december = D(2026, 10, 1), D(2026, 11, 1), D(2026, 12, 1)
        months = [
            MonthAnswers(october, True, None, None),              # not answered: blocks
            MonthAnswers(november, True, False, None),             # "unknown": an answer, fine
            MonthAnswers(december, True, True, Decimal('1500.00')),
        ]

        self.assertEqual(self.codes(ANSWERED, months), [('MONTH_INCOME_MISSING', october)])

    def test_not_insured_elsewhere_needs_nothing_more(self):
        self.assertEqual(self.codes(ANSWERED, [MonthAnswers(D(2026, 10, 1), False, None, None)]), [])


class DeclarationActionsTests(SimpleTestCase):
    ADMIN = {Perm.ASSIGNMENT_WRITE, Perm.COMPLIANCE_WRITE}

    def test_open_from_the_draft_until_the_fee_is_approved(self):
        """ADR-0002: any time after the assignment exists; the calculation waits for it."""
        for status in ('DRAFT', 'ACTIVE', 'COMPLETED', 'ACCEPTED'):
            with self.subTest(status=status):
                self.assertEqual(declaration_actions(assignment_status=status, latest_status=None, ready=False,
                                                     permission_codes=self.ADMIN), ['create_declaration'])
        for status in ('CALCULATED', 'CONTRACT_READY', 'CANCELLED'):
            with self.subTest(status=status):
                self.assertEqual(declaration_actions(assignment_status=status, latest_status='CONFIRMED', ready=True,
                                                     permission_codes=self.ADMIN), [])

    def test_draft_can_be_confirmed_only_when_complete(self):
        self.assertEqual(declaration_actions(assignment_status='ACTIVE', latest_status='DRAFT', ready=False,
                                             permission_codes=self.ADMIN), ['update_declaration'])
        self.assertEqual(declaration_actions(assignment_status='ACTIVE', latest_status='DRAFT', ready=True,
                                             permission_codes=self.ADMIN),
                         ['update_declaration', 'confirm_declaration'])

    def test_after_confirm_a_new_version(self):
        self.assertEqual(declaration_actions(assignment_status='COMPLETED', latest_status='CONFIRMED', ready=False,
                                             permission_codes=self.ADMIN), ['create_declaration'])
