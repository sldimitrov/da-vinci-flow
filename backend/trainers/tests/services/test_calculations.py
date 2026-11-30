"""The fee calculation after the course (UC-B7, ADR-0002)."""
import datetime
from decimal import Decimal

from django.test import TestCase

from audit.models import AuditEvent
from core.services.company import company_update
from legal.models import LegalRuleSet
from legal.services.rule_sets import rule_set_activate, rule_set_create_version, rule_set_update
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.services.payments import confirm_payments, reverse_payment
from participants.tests.helpers import make_open_course, make_participant
from shared.domain.errors import DomainError
from trainers.services.assignments import assignment_fee_share_update
from trainers.services.calculations import calculation_approve, calculation_create
from trainers.tests.helpers import make_accepted, make_accountant, make_admin, use_legal_rules

D = Decimal


def pay(user, course, amount):
    """A participant who paid `amount` for the course in one payment; returns the payment."""
    enrollment = create_enrollment(user=user, course_id=course.id, participant_id=make_participant(user).id)
    set_price(user=user, enrollment_id=enrollment.id, list_price=amount)
    set_payment_plan(user=user, enrollment_id=enrollment.id, option='ONE_TIME')
    activate(user=user, enrollment_id=enrollment.id)
    confirm_payments(user=user, enrollment_id=enrollment.id, sequence_numbers=[1],
                     received_on=datetime.date(2026, 10, 1))
    return enrollment.allocations.get()


class CalculationTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.accountant = make_accountant(self.admin.company)
        self.course = make_open_course(self.admin)
        use_legal_rules(self.admin)

    def calculate(self, assignment, **values):
        return calculation_create(user=self.accountant, assignment_id=assignment.id, **values)

    def test_half_of_the_money_received_for_one_trainer(self):
        pay(self.admin, self.course, D('600'))
        pay(self.admin, self.course, D('400'))
        assignment = make_accepted(self.admin, course=self.course)

        calculation = self.calculate(assignment, planned_payment_date=datetime.date(2027, 3, 15))

        self.assertEqual((calculation.version_no, calculation.status), (1, 'DRAFT'))
        self.assertEqual((calculation.revenue_received, calculation.fee_percent, calculation.share_percent),
                         (D('1000'), D('50'), D('100')))
        self.assertEqual((calculation.suggested_gross, calculation.gross_amount), (D('500.00'), D('500.00')))
        # All 500 in the last service month (February): 375 after expenses, under the minimum wage and not
        # insured elsewhere → no contributions; tax 10% of 375, paid in Q1.
        self.assertEqual((calculation.allocation_policy, calculation.employee_contributions, calculation.withheld_tax,
                          calculation.net_amount), ('LAST_MONTH', D('0.00'), D('37.50'), D('462.50')))
        net = calculation.details_snapshot['net']
        self.assertEqual([m['amount'] for m in net['months']], ['0.00', '0.00', '0.00', '500.00'])
        self.assertEqual([m['rule']['code'] for m in net['months']],
                         ['BG-CIVIL-2026-08', 'BG-CIVIL-2026-08', 'TEST-2027', 'TEST-2027'])
        self.assertEqual(calculation.tax_rule_set.code, 'TEST-2027')

    def test_the_accountant_can_split_the_months_with_a_reason(self):
        pay(self.admin, self.course, D('1000'))
        assignment = make_accepted(self.admin, course=self.course)
        months = [{'month': datetime.date(2026, 11, 1), 'amount': D('500.00')}] + [
            {'month': datetime.date(y, m, 1), 'amount': D('0.00')} for y, m in ((2026, 12), (2027, 1), (2027, 2))]

        with self.assertRaises(DomainError) as error:
            self.calculate(assignment, month_amounts=months)
        self.assertEqual(error.exception.code, 'ALLOCATION_REASON_REQUIRED')
        with self.assertRaises(DomainError) as error:
            self.calculate(assignment, month_amounts=months[:2], allocation_reason='Всичко през ноември')
        self.assertEqual(error.exception.code, 'ALLOCATION_MONTHS_MISMATCH')

        calculation = self.calculate(assignment, month_amounts=months, allocation_reason='Всичко през ноември')
        self.assertEqual((calculation.allocation_policy, calculation.allocation_reason),
                         ('ACCOUNTANT_MANUAL', 'Всичко през ноември'))
        self.assertEqual([m['amount'] for m in calculation.details_snapshot['net']['months']],
                         ['500.00', '0.00', '0.00', '0.00'])

    def test_a_new_rule_version_makes_the_draft_stale_and_old_approvals_keep_their_rules(self):
        """Spec 11 LR-2026-09: a rule change never alters an approved calculation."""
        pay(self.admin, self.course, D('1000'))
        first = make_accepted(self.admin, course=self.course, fee_share_percent=D('50'))
        second = make_accepted(self.admin, course=self.course, fee_share_percent=D('50'))
        approved = calculation_approve(user=self.accountant, calculation_id=self.calculate(first).id)
        draft = self.calculate(second)

        august = LegalRuleSet.objects.get(code='BG-CIVIL-2026-08', status='ACTIVE')
        new = rule_set_create_version(user=self.admin, rule_set_id=august.id)
        rule_set_update(user=self.admin, rule_set_id=new.id,
                        data={'parameters': {**new.parameters, 'advance_tax_rate': '0.12'}})
        rule_set_activate(user=self.accountant, rule_set_id=new.id)

        with self.assertRaises(DomainError) as error:
            calculation_approve(user=self.accountant, calculation_id=draft.id)
        self.assertEqual(error.exception.details['changed'], ['legal_rules'])
        approved.refresh_from_db()
        self.assertEqual(approved.details_snapshot['net']['months'][0]['rule']['id'], str(august.id))

    def test_reversed_payments_do_not_count_and_the_company_percent_is_used(self):
        pay(self.admin, self.course, D('600'))
        reverse_payment(user=self.admin, allocation_id=pay(self.admin, self.course, D('400')).id, reason='Грешка')
        company_update(user=self.admin, data={'trainer_fee_percent': D('40')})
        assignment = make_accepted(self.admin, course=self.course)

        calculation = self.calculate(assignment)

        self.assertEqual((calculation.revenue_received, calculation.gross_amount), (D('600'), D('240.00')))

    def test_two_trainers_split_by_share_and_shares_must_add_up(self):
        pay(self.admin, self.course, D('1000'))
        first = make_accepted(self.admin, course=self.course)
        assignment_fee_share_update(user=self.admin, assignment_id=first.id, fee_share_percent=D('70'))
        second = make_accepted(self.admin, course=self.course)

        with self.assertRaises(DomainError) as error:  # 70 + 100
            self.calculate(first)
        self.assertEqual(error.exception.code, 'FEE_SHARES_NOT_100')

        assignment_fee_share_update(user=self.admin, assignment_id=second.id, fee_share_percent=D('30'))
        self.assertEqual([self.calculate(a).gross_amount for a in (first, second)], [D('350.00'), D('150.00')])

    def test_an_override_needs_a_reason_and_is_audited(self):
        assignment = make_accepted(self.admin, course=self.course)
        with self.assertRaises(DomainError) as error:
            self.calculate(assignment, gross_override=D('300'))
        self.assertEqual(error.exception.code, 'OVERRIDE_REASON_REQUIRED')

        calculation = self.calculate(assignment, gross_override=D('300'), override_reason='Допълнителни часове')

        self.assertEqual((calculation.suggested_gross, calculation.gross_amount), (D('0.00'), D('300')))
        event = AuditEvent.objects.get(action='CALCULATION_CREATED')
        self.assertEqual(event.metadata_json['override_reason'], 'Допълнителни часове')

    def test_blocked_until_the_declaration_is_confirmed(self):
        assignment = make_accepted(self.admin, course=self.course, declaration=False)

        with self.assertRaises(DomainError) as error:
            self.calculate(assignment)
        self.assertEqual(error.exception.code, 'DECLARATION_NOT_CONFIRMED')

    def test_recalculating_voids_the_old_draft(self):
        assignment = make_accepted(self.admin, course=self.course)
        first = self.calculate(assignment)
        pay(self.admin, self.course, D('200'))

        second = self.calculate(assignment)

        first.refresh_from_db()
        self.assertEqual((first.status, second.version_no, second.gross_amount), ('VOID', 2, D('100.00')))

    def test_approve_locks_it_and_later_payments_change_nothing(self):
        pay(self.admin, self.course, D('1000'))
        assignment = make_accepted(self.admin, course=self.course)
        calculation = self.calculate(assignment)

        approved = calculation_approve(user=self.accountant, calculation_id=calculation.id)
        pay(self.admin, self.course, D('500'))

        approved.refresh_from_db()
        assignment.refresh_from_db()
        self.assertEqual((approved.status, approved.gross_amount, assignment.status),
                         ('APPROVED', D('500.00'), 'CALCULATED'))
        self.assertIsNotNone(approved.locked_at)
        with self.assertRaises(DomainError):
            self.calculate(assignment)

    def test_a_draft_made_with_an_old_share_cannot_be_approved(self):
        assignment = make_accepted(self.admin, course=self.course)
        calculation = self.calculate(assignment)
        # A second trainer joins: 50% + 50%, so the shares add up again, but the draft still says 100%.
        assignment_fee_share_update(user=self.admin, assignment_id=assignment.id, fee_share_percent=D('50'))
        make_accepted(self.admin, course=self.course, fee_share_percent=D('50'))

        with self.assertRaises(DomainError) as error:
            calculation_approve(user=self.accountant, calculation_id=calculation.id)
        self.assertEqual((error.exception.code, error.exception.details['changed']),
                         ('CALCULATION_STALE', ['share_percent']))
