"""Test data helpers for Process A. Synthetic values only."""
from courses.services.courses import change_status
from courses.tests.helpers import make_admin, make_course
from participants.services.participants import create_participant, create_payer


def make_open_course(user, **overrides):
    course = make_course(user, **overrides)
    return change_status(user=user, course_id=course.id, action='open')


def make_participant(user, first_name='Иван', last_name='Петров', **extra):
    return create_participant(user=user, first_name=first_name, last_name=last_name, **extra)


def make_payer(user, display_name='Мария Петрова (майка)', **extra):
    return create_payer(user=user, display_name=display_name, **extra)


__all__ = ['make_admin', 'make_open_course', 'make_participant', 'make_payer']
