"""Test data helpers for trainers. Synthetic values only.

The make_* helpers walk an assignment through the ADR-0002 order:
DRAFT → ACTIVE → COMPLETED → ACCEPTED → CALCULATED → CONTRACT_READY.
"""
import contextlib
import datetime
import itertools
from decimal import Decimal
from unittest import mock

from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from courses.tests.helpers import make_admin, make_course
from demo_data.synthetic import synthetic_egn, synthetic_iban
from legal.domain.choices import RuleSetStatus
from legal.models import LegalRuleSet
from legal.services.rule_sets import rule_set_activate
from trainers.domain.declaration_rules import service_months
from trainers.services.acceptances import acceptance_finalize, acceptance_start
from trainers.services.assignments import (
    assignment_activate,
    assignment_complete,
    assignment_contract_prepare,
    assignment_create,
)
from trainers.services.calculations import calculation_approve, calculation_create
from trainers.services.declarations import declaration_confirm, declaration_create, declaration_update
from trainers.services.trainers import trainer_create

# The default course (courses.tests.helpers.make_course) runs 2026-11-02 … 2027-02-26.
DURING_COURSE = datetime.date(2026, 12, 1)
AFTER_COURSE = datetime.date(2027, 3, 1)
CONTRACT_FEE = Decimal('1200.00')

# Every module that reads "today" for the assignment rules.
TODAY_USERS = ['trainers.selectors.assignments', 'trainers.services.assignments', 'trainers.services.acceptances']

_identity_counter = itertools.count(1)


def make_accountant(company):
    user = make_user(company=company)
    assign_roles(user, [RoleCode.ACCOUNTANT])
    return user


def make_trainer(user, first_name='Георги', last_name='Иванов', address='ул. Тестова 1, София', **extra):
    """A trainer with a synthetic ЕГН and IBAN, unique per call (demo_data.synthetic)."""
    n = next(_identity_counter)
    identity = {'personal_id_type': 'EGN', 'personal_id': synthetic_egn(n), 'payout_iban': synthetic_iban(n)}
    return trainer_create(user=user, first_name=first_name, last_name=last_name, address=address,
                          **{**identity, **extra})


def make_assignment(user, *, trainer=None, course=None, **extra):
    return assignment_create(user=user, trainer_id=(trainer or make_trainer(user)).id,
                             course_id=(course or make_course(user)).id, **extra)


def make_active(user, **extra):
    assignment = make_assignment(user, **extra)
    with today_is(DURING_COURSE):
        return assignment_activate(user=user, assignment_id=assignment.id)


def make_completed(user, **extra):
    assignment = make_active(user, **extra)
    return assignment_complete(user=user, assignment_id=assignment.id)


def confirm_declaration(user, assignment):
    """A complete, confirmed declaration: not self-insured, not insured elsewhere in any month."""
    declaration = declaration_create(user=user, assignment_id=assignment.id)
    months = [{'period_month': m, 'insured_on_other_ground': False}
              for m in service_months(assignment.service_start_date, assignment.service_end_date)]
    declaration_update(user=user, declaration_id=declaration.id, months=months,
                       data={'declared_at': datetime.date(2026, 10, 20), 'declared_place': 'София',
                             'self_insured': False})
    return declaration_confirm(user=user, declaration_id=declaration.id)


def make_accepted(user, *, declaration=True, **extra):
    assignment = make_completed(user, **extra)
    if declaration:
        confirm_declaration(user, assignment)
    acceptance = acceptance_start(user=user, assignment_id=assignment.id)
    with today_is(AFTER_COURSE):
        acceptance_finalize(user=user, acceptance_id=acceptance.id, result='ACCEPTED',
                            acceptance_date=AFTER_COURSE, delivered_volume='24 учебни часа')
    assignment.refresh_from_db()
    return assignment


def use_legal_rules(user):
    """ACTIVE rules for every date the tests use: the seeded 2026 sets, and a 2027+ copy of the August set.

    Idempotent. The 2027 set is test data only (the real 2027 values come as a new rule set)."""
    accountant = make_accountant(user.company)
    for draft in LegalRuleSet.objects.filter(status=RuleSetStatus.DRAFT, code__startswith='BG-CIVIL-2026'):
        if not LegalRuleSet.objects.filter(code=draft.code, status=RuleSetStatus.ACTIVE).exists():
            rule_set_activate(user=accountant, rule_set_id=draft.id)
    if not LegalRuleSet.objects.filter(code='TEST-2027').exists():
        august = LegalRuleSet.objects.get(code='BG-CIVIL-2026-08', status=RuleSetStatus.ACTIVE)
        test_set = LegalRuleSet.objects.create(
            code='TEST-2027', version_no=1, valid_from=datetime.date(2027, 1, 1), parameters=august.parameters,
            checksum=august.checksum)
        rule_set_activate(user=accountant, rule_set_id=test_set.id)


def make_calculated(user, *, accountant=None, gross_override=CONTRACT_FEE, **extra):
    """Approved with a fee of 1200.00 by default (an override, as the course has no payments)."""
    use_legal_rules(user)
    assignment = make_accepted(user, **extra)
    accountant = accountant or make_accountant(user.company)
    calculation = calculation_create(user=accountant, assignment_id=assignment.id, gross_override=gross_override,
                                     override_reason='Сума за теста' if gross_override is not None else None)
    calculation_approve(user=accountant, calculation_id=calculation.id)
    assignment.refresh_from_db()
    return assignment


def make_contract_ready(user, **extra):
    """An assignment with a draft contract of 1200.00 (from the approved calculation), due in 14 days."""
    assignment = make_calculated(user, **extra)
    contract = assignment_contract_prepare(user=user, assignment_id=assignment.id, payment_due_days=14)
    return contract.assignment, contract


@contextlib.contextmanager
def today_is(day):
    with contextlib.ExitStack() as stack:
        for module in TODAY_USERS:
            stack.enter_context(mock.patch(f'{module}.business_today', return_value=day))
        yield


def on_day(day):
    """Patch "today" for the assignment rules, e.g. @on_day(DURING_COURSE)."""
    def decorate(test):
        for module in TODAY_USERS:
            test = mock.patch(f'{module}.business_today', return_value=day)(test)
        return test
    return decorate


__all__ = ['AFTER_COURSE', 'CONTRACT_FEE', 'DURING_COURSE', 'confirm_declaration', 'make_accepted',
           'make_accountant', 'make_active', 'make_admin', 'make_assignment', 'make_calculated', 'make_completed',
           'make_contract_ready', 'make_course', 'make_trainer', 'on_day', 'today_is', 'use_legal_rules']
