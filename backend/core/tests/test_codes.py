from django.test import TestCase

from core.models import BusinessCounter
from core.services.codes import next_code
from core.tests.helpers import make_company


class NextCodeTests(TestCase):
    def test_numbers_count_up_per_company_and_year(self):
        company = make_company()

        codes = [next_code(company, 'CRS', year=2026) for _ in range(3)]

        self.assertEqual(codes, ['CRS-2026-0001', 'CRS-2026-0002', 'CRS-2026-0003'])

    def test_each_year_starts_again_at_one(self):
        company = make_company()
        next_code(company, 'CRS', year=2026)

        self.assertEqual(next_code(company, 'CRS', year=2027), 'CRS-2027-0001')

    def test_companies_and_prefixes_have_separate_counters(self):
        first, second = make_company(), make_company()
        next_code(first, 'CRS', year=2026)

        self.assertEqual(next_code(second, 'CRS', year=2026), 'CRS-2026-0001')
        self.assertEqual(next_code(first, 'TRN', year=2026), 'TRN-2026-0001')

    def test_counter_row_holds_the_next_value(self):
        company = make_company()
        next_code(company, 'CRS', year=2026)
        next_code(company, 'CRS', year=2026)

        self.assertEqual(BusinessCounter.objects.get(company=company, counter_key='CRS:2026').next_value, 3)
