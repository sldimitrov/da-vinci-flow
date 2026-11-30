import importlib
from decimal import Decimal

from django.test import SimpleTestCase

from legal.domain.parameters import ParameterError, parameters_checksum, parameters_dump, parameters_parse

_seed_values = importlib.import_module('legal.migrations.0002_seed_bg_civil_2026')


class ParametersTests(SimpleTestCase):
    def test_the_seeded_values_parse_and_their_checksum_matches(self):
        """The migration writes its values out literally; they must stay canonical for the checksum."""
        for code, _from, _to, params in _seed_values.RULE_SETS:
            with self.subTest(code=code):
                parsed = parameters_parse(params)
                self.assertEqual(parameters_dump(parsed), params)
                self.assertEqual(parameters_checksum(parsed), _seed_values.checksum(params))
        august = parameters_parse(_seed_values.RULE_SETS[1][3])
        self.assertEqual((august.max_monthly_insurable_income, august.components[0].person_rate),
                         (Decimal('2300.00'), Decimal('0.0658')))

    def test_invalid_values_are_reported_per_field(self):
        with self.assertRaises(ParameterError) as error:
            parameters_parse({'recognized_expense_rate': '1.5', 'advance_tax_rate': 'x', 'min_monthly_wage': '-1',
                              'max_monthly_insurable_income': '2300', 'rounding': 'UP',
                              'components': [{'code': '', 'label': 'a', 'person_rate': '0.1', 'payer_rate': '0.1',
                                              'cohort': 'SOMEONE'}]})
        self.assertEqual(set(error.exception.errors), {
            'recognized_expense_rate', 'advance_tax_rate', 'min_monthly_wage', 'rounding',
            'components.0.code', 'components.0.cohort'})
