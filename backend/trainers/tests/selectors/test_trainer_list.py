from django.test import TestCase

from trainers.selectors.trainers import trainer_list
from trainers.tests.helpers import make_admin, make_trainer


class TrainerListTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        make_trainer(self.user, first_name='Георги', last_name='Иванов', email='g.ivanov@example.test')
        make_trainer(self.user, first_name='Анна', last_name='Белчева')
        make_trainer(make_admin(), first_name='Чужд', last_name='Обучител')

    def names(self, **filters):
        return [t.full_name for t in trainer_list(user=self.user, filters=filters)]

    def test_own_company_sorted_by_last_name(self):
        self.assertEqual(self.names(), ['Анна Белчева', 'Георги Иванов'])

    def test_search_every_word_by_name_code_or_email(self):
        self.assertEqual(self.names(q='георги иванов'), ['Георги Иванов'])
        self.assertEqual(self.names(q='example.test'), ['Георги Иванов'])
        self.assertEqual(self.names(q='TRN-2026-0002'), ['Анна Белчева'])

    def test_sort_and_status(self):
        self.assertEqual(self.names(sort='-code'), ['Анна Белчева', 'Георги Иванов'])
        self.assertEqual(self.names(status='ARCHIVED'), [])
