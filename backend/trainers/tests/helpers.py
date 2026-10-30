"""Test data helpers for trainers. Synthetic values only."""
import datetime
import itertools
from decimal import Decimal
from unittest import mock

from courses.tests.helpers import make_admin, make_course
from demo_data.synthetic import synthetic_egn, synthetic_iban
from trainers.services.assignments import assignment_contract_prepare, assignment_create
from trainers.services.trainers import trainer_create

# The default course (courses.tests.helpers.make_course) runs 2026-11-02 … 2027-02-26.
DURING_COURSE = datetime.date(2026, 12, 1)


_identity_counter = itertools.count(1)


def make_trainer(user, first_name='Георги', last_name='Иванов', address='ул. Тестова 1, София', **extra):
    """A trainer with a synthetic ЕГН and IBAN, unique per call (demo_data.synthetic)."""
    n = next(_identity_counter)
    identity = {'personal_id_type': 'EGN', 'personal_id': synthetic_egn(n), 'payout_iban': synthetic_iban(n)}
    return trainer_create(user=user, first_name=first_name, last_name=last_name, address=address,
                          **{**identity, **extra})


def make_assignment(user, *, trainer=None, course=None, **extra):
    return assignment_create(user=user, trainer_id=(trainer or make_trainer(user)).id,
                             course_id=(course or make_course(user)).id, **extra)


def make_contract_ready(user, **extra):
    """An assignment with a draft contract of 1200.00, due 14 days after acceptance."""
    assignment = make_assignment(user, **extra)
    contract = assignment_contract_prepare(user=user, assignment_id=assignment.id, gross_fee=Decimal('1200.00'),
                                           payment_due_days=14)
    return contract.assignment, contract


def on_day(day):
    """Patch "today" for the assignment rules, e.g. @on_day(DURING_COURSE)."""
    def decorate(test):
        test = mock.patch('trainers.selectors.assignments.business_today', return_value=day)(test)
        return mock.patch('trainers.services.assignments.business_today', return_value=day)(test)
    return decorate


__all__ = ['DURING_COURSE', 'make_admin', 'make_assignment', 'make_contract_ready', 'make_course', 'make_trainer',
           'on_day']
