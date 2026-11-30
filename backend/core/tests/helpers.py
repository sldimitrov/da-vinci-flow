"""Test data helpers. Synthetic values only, never real company or personal data."""
import itertools

from core.models import Company, User

_counter = itertools.count(1)

# TODO: Think about using Pytest X Faker X FactoryBoy for the test
def make_company(**overrides):
    n = next(_counter)
    values = {
        'legal_name': f'Test Company {n} EOOD',
        'eik': f'{100000000 + n}',
        'registered_address': 'Test Street 1, Test City',
        'default_currency': 'EUR',
    }
    values.update(overrides)
    return Company.objects.create(**values)


def make_user(company=None, email=None, password='Test-password-42', **extra):
    n = next(_counter)
    return User.objects.create_user(
        email=email or f'user{n}@example.test',
        full_name=f'Test User {n}',
        company=company or make_company(),
        password=password,
        **extra,
    )
