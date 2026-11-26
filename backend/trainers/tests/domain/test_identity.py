import datetime

from django.test import SimpleTestCase

from demo_data.synthetic import synthetic_egn, synthetic_iban
from trainers.domain.identity import (
    egn_birth_date,
    group_iban,
    iban_error,
    mask_iban,
    mask_personal_id,
    normalize,
    personal_id_error,
)


class PersonalIdTests(SimpleTestCase):
    def test_a_valid_egn(self):
        self.assertIsNone(personal_id_error('EGN', synthetic_egn(1)))

    def test_wrong_check_digit_impossible_date_or_format(self):
        egn = synthetic_egn(1)
        wrong_check = egn[:9] + str((int(egn[9]) + 1) % 10)
        self.assertEqual(personal_id_error('EGN', wrong_check), 'INVALID_CHECKSUM')
        self.assertEqual(personal_id_error('EGN', '8013010001'), 'INVALID_DATE')   # month 13
        self.assertEqual(personal_id_error('EGN', '80010100'), 'INVALID_FORMAT')

    def test_birth_dates_across_centuries(self):  # months +20 = 1800s, +40 = 2000s
        self.assertEqual(egn_birth_date('8001020011'), datetime.date(1980, 1, 2))
        self.assertEqual(egn_birth_date('0541150000'), datetime.date(2005, 1, 15))
        self.assertEqual(egn_birth_date('9921010000'), datetime.date(1899, 1, 1))

    def test_lnch_has_its_own_checksum(self):
        digits = '100000000'
        check = sum(int(d) * w for d, w in zip(digits, (21, 19, 17, 13, 11, 9, 7, 3, 1))) % 10
        self.assertIsNone(personal_id_error('LNCH', digits + str(check)))
        self.assertEqual(personal_id_error('LNCH', digits + str((check + 1) % 10)), 'INVALID_CHECKSUM')


class IbanTests(SimpleTestCase):
    def test_valid_with_spaces_and_lower_case(self):
        self.assertIsNone(iban_error(normalize(group_iban(synthetic_iban(3)).lower())))

    def test_wrong_check_digits_or_length(self):
        iban = synthetic_iban(3)
        self.assertEqual(iban_error(iban[:2] + '00' + iban[4:]), 'INVALID_CHECKSUM')
        self.assertEqual(iban_error(iban[:-1]), 'INVALID_FORMAT')


class MaskingTests(SimpleTestCase):
    def test_only_the_last_four_are_shown(self):
        self.assertEqual(mask_personal_id('8001020011'), '******0011')
        self.assertEqual(mask_iban('BG97TEST96611100000001'), 'BG** **** **** 0001')
        self.assertIsNone(mask_iban(None))
