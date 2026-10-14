"""Test data helpers for trainers. Synthetic values only."""
from courses.tests.helpers import make_admin
from trainers.services.trainers import trainer_create


def make_trainer(user, first_name='Георги', last_name='Иванов', address='ул. Тестова 1, София', **extra):
    return trainer_create(user=user, first_name=first_name, last_name=last_name, address=address, **extra)


__all__ = ['make_admin', 'make_trainer']
