"""Test data helpers for courses. Synthetic values only."""
import datetime

from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from courses.services.courses import create_course


def make_admin(company=None, **extra):
    user = make_user(company=company, **extra)
    assign_roles(user, [RoleCode.ADMIN])
    return user


def make_course(user, **overrides):
    values = {
        'name': 'Excel за начинаещи',
        'start_date': datetime.date(2026, 11, 2),
        'end_date': datetime.date(2027, 2, 26),
        'currency': 'EUR',
    }
    values.update(overrides)
    return create_course(user=user, **values)
