import datetime
from decimal import Decimal

from django.test import TestCase

from audit.models import AuditEvent
from shared.domain.errors import DomainError
from trainers.models import InsuranceDeclaration
from trainers.services.declarations import declaration_confirm, declaration_create, declaration_update
from trainers.tests.helpers import make_admin, make_assignment, make_calculated

D = datetime.date
# The default course runs 2026-11-02 … 2027-02-26: four service months.
MONTHS = [D(2026, 11, 1), D(2026, 12, 1), D(2027, 1, 1), D(2027, 2, 1)]
COMPLETE = {'declared_at': D(2026, 10, 20), 'declared_place': 'София', 'self_insured': False, 'pensioner': False}


def all_months(**answers):
    return [{'period_month': month, **answers} for month in MONTHS]


class DeclarationCreateTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.assignment = make_assignment(self.user)

    def test_a_draft_with_one_row_per_service_month(self):
        declaration = declaration_create(user=self.user, assignment_id=self.assignment.id)

        self.assertEqual((declaration.version_no, declaration.status), (1, 'DRAFT'))
        self.assertEqual([m.period_month for m in declaration.months.all()], MONTHS)
        self.assertTrue(all(m.insured_on_other_ground is None for m in declaration.months.all()))  # no guessing
        # Not asked on screen since 2026-10-29: stored as "Не".
        self.assertEqual((declaration.pensioner, declaration.reduced_work_capacity), (False, False))

    def test_not_after_the_fee_is_approved(self):
        calculated = make_calculated(self.user)

        with self.assertRaises(DomainError) as error:
            declaration_create(user=self.user, assignment_id=calculated.id)
        self.assertEqual(error.exception.code, 'INVALID_STATE')

    def test_one_draft_at_a_time(self):
        declaration_create(user=self.user, assignment_id=self.assignment.id)

        with self.assertRaises(DomainError) as error:
            declaration_create(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual(error.exception.code, 'DECLARATION_DRAFT_EXISTS')


class DeclarationUpdateAndConfirmTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.assignment = make_assignment(self.user)
        self.declaration = declaration_create(user=self.user, assignment_id=self.assignment.id)

    def update(self, data=None, months=None):
        return declaration_update(user=self.user, declaration_id=self.declaration.id, data=data or {}, months=months)

    def test_a_half_filled_draft_can_be_saved_but_not_confirmed(self):
        self.update({'self_insured': False}, [{'period_month': MONTHS[0], 'insured_on_other_ground': False}])

        with self.assertRaises(DomainError) as error:
            declaration_confirm(user=self.user, declaration_id=self.declaration.id)
        codes = {b['code'] for b in error.exception.details['blockers']}
        self.assertEqual(codes, {'DECLARED_AT_MISSING', 'MONTH_INSURED_MISSING'})
        self.assertEqual(error.exception.http_status, 422)

    def test_answers_are_normalised(self):
        self.update(months=[
            {'period_month': MONTHS[0], 'insured_on_other_ground': True, 'other_ground_basis': 'трудов договор',
             'other_insurable_income': Decimal('1500.00')},
            {'period_month': MONTHS[1], 'insured_on_other_ground': True, 'other_income_known': False,
             'other_insurable_income': Decimal('99.00')},
        ])

        first, second = self.declaration.months.all()[:2]
        self.assertEqual((first.other_income_known, first.other_insurable_income), (True, Decimal('1500.00')))
        self.assertEqual((second.other_income_known, second.other_insurable_income), (False, None))
        # Answering "no" later clears the details of a "yes".
        self.update(months=[{'period_month': MONTHS[0], 'insured_on_other_ground': False}])
        first.refresh_from_db()
        self.assertEqual((first.other_ground_basis, first.other_insurable_income), (None, None))

    def test_confirm_locks_and_copies_the_status_into_every_month(self):
        self.update(COMPLETE, all_months(insured_on_other_ground=False))

        confirmed = declaration_confirm(user=self.user, declaration_id=self.declaration.id)

        self.assertEqual(confirmed.status, 'CONFIRMED')
        self.assertIsNotNone(confirmed.locked_at)
        self.assertEqual({(m.self_insured, m.pensioner) for m in confirmed.months.all()}, {(False, False)})
        with self.assertRaises(DomainError) as error:
            self.update({'declared_place': 'Пловдив'})
        self.assertEqual(error.exception.code, 'DECLARATION_LOCKED')

    def test_a_new_version_is_prefilled_and_supersedes_on_confirm(self):
        self.update(COMPLETE, all_months(insured_on_other_ground=False))
        declaration_confirm(user=self.user, declaration_id=self.declaration.id)

        second = declaration_create(user=self.user, assignment_id=self.assignment.id)
        self.assertEqual((second.version_no, second.declared_place, second.months.first().insured_on_other_ground),
                         (2, 'София', False))
        declaration_update(user=self.user, declaration_id=second.id, data={'pensioner': True})
        declaration_confirm(user=self.user, declaration_id=second.id)

        statuses = dict(InsuranceDeclaration.objects.values_list('version_no', 'status'))
        self.assertEqual(statuses, {1: 'SUPERSEDED', 2: 'CONFIRMED'})

    def test_audit_has_field_names_not_answers(self):
        self.update({'pensioner': True, 'reduced_work_capacity': True})

        event = AuditEvent.objects.get(action='DECLARATION_UPDATED')
        self.assertEqual(sorted(event.metadata_json['changed_fields']), ['pensioner', 'reduced_work_capacity'])
        self.assertIsNone(event.after_json)

    def test_unknown_month_and_future_date_are_refused(self):
        for data, months, code in [({}, [{'period_month': D(2030, 1, 1), 'insured_on_other_ground': False}],
                                    'UNKNOWN_MONTH'),
                                   ({'declared_at': D(2099, 1, 1)}, None, 'DECLARED_IN_FUTURE')]:
            with self.subTest(code=code), self.assertRaises(DomainError) as error:
                self.update(data, months)
            self.assertEqual(error.exception.code, code)
