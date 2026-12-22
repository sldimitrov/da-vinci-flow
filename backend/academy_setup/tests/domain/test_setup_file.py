import datetime

from django.test import SimpleTestCase

from academy_setup.catalog import COURSES
from academy_setup.domain.setup_file import SetupFileError, setup_file_parse
from academy_setup.tests.helpers import setup_bytes, setup_data


class SetupFileParseTests(SimpleTestCase):
    def problems(self, data) -> str:
        content = data if isinstance(data, bytes) else setup_bytes(data)
        with self.assertRaises(SetupFileError) as caught:
            setup_file_parse(content, course_codes=set(COURSES))
        return '\n'.join(caught.exception.problems)

    def test_valid_file(self):
        setup = setup_file_parse(b'\xef\xbb\xbf' + setup_bytes(), course_codes=set(COURSES))  # BOM from Notepad

        self.assertEqual((setup.course_start, setup.course_end),
                         (datetime.date(2027, 1, 4), datetime.date(2027, 6, 30)))
        self.assertEqual([t.has_identity for t in setup.trainers], [False, True, False])

    def test_not_json(self):
        self.assertIn('not valid UTF-8 JSON (line 1)', self.problems(b'{oops'))

    def test_all_problems_are_listed_at_once(self):
        data = setup_data()
        data['company']['eik'] = ''
        data['company']['default_currency'] = 'BGN'
        data['course_dates']['end'] = '2026-01-01'
        data['users'][1]['email'] = 'TESTER1@example.test'
        data['trainers'][0]['courses'] = ['99-NOPE']
        data['trainers'][2]['fone'] = '1'

        found = self.problems(data)

        for expected in ('company.eik: is required', 'must be EUR', 'the end is before the start', 'the same email',
                         'trainers[1].courses: unknown course ID "99-NOPE"', 'trainers[3]: unknown field "fone"'):
            self.assertIn(expected, found)

    def test_course_with_two_trainers(self):
        data = setup_data()
        data['trainers'][2]['courses'] = ['01-PYTHON']
        self.assertIn('the same course', self.problems(data))

    def test_identity_is_all_or_nothing_and_never_repeated(self):
        data = setup_data()
        data['trainers'][0]['personal_id'] = '1234567890'
        data['trainers'][1]['payout_iban'] = 'BG00SECRET'

        found = self.problems(data)

        self.assertIn('trainers[1]: give the personal number, its type and the IBAN together', found)
        self.assertIn('trainers[2].payout_iban', found)
        self.assertNotIn('1234567890', found)
        self.assertNotIn('BG00SECRET', found)
