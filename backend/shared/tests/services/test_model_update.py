from django.test import TestCase

from courses.tests.helpers import make_admin, make_course
from shared.services.model_update import model_update


class ModelUpdateTests(TestCase):
    def setUp(self):
        self.course = make_course(make_admin(), notes='old')

    def test_changes_only_listed_fields_that_differ(self):
        course, changed = model_update(instance=self.course, fields=['name', 'notes'],
                                       data={'name': self.course.name, 'notes': 'new', 'currency': 'BGN'})

        course.refresh_from_db()
        self.assertEqual(changed, ['notes'])
        self.assertEqual((course.notes, course.currency), ('new', 'EUR'))
        self.assertIsNotNone(course.updated_at)

    def test_nothing_changed_saves_nothing(self):
        course, changed = model_update(instance=self.course, fields=['notes'], data={'notes': 'old'},
                                       extra={'lock_version': 99})

        course.refresh_from_db()
        self.assertEqual((changed, course.lock_version, course.updated_at), ([], 1, None))

    def test_extra_values_are_saved_with_a_change(self):
        course, _ = model_update(instance=self.course, fields=['notes'], data={'notes': 'new'},
                                 extra={'lock_version': 2})

        course.refresh_from_db()
        self.assertEqual(course.lock_version, 2)
