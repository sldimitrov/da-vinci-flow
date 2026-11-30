from django.db import IntegrityError, transaction
from django.test import TestCase

from core.models import Company
from core.tests.helpers import make_company


class CompanyConstraintTests(TestCase):
    """Rules enforced by the database itself (spec 07 §4.1)."""

    def assert_rejected(self, **values):
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_company(**values)

    def test_eik_is_unique(self):
        make_company(eik='111111111')
        self.assert_rejected(eik='111111111')

    def test_currency_must_be_three_uppercase_letters(self):
        self.assert_rejected(default_currency='eur')
        self.assert_rejected(default_currency='EU')
        self.assertEqual(make_company(default_currency='BGN').default_currency, 'BGN')

    def test_status_must_be_known(self):
        self.assert_rejected(status='DELETED')

    def test_table_is_in_app_schema(self):
        self.assertEqual(Company._meta.db_table, 'companies')


class CompanyTimestampTests(TestCase):
    def test_updated_at_is_empty_until_the_first_change(self):
        company = make_company()
        self.assertIsNone(company.updated_at)

        company.legal_name = 'Renamed EOOD'
        company.save()

        self.assertIsNotNone(company.updated_at)
