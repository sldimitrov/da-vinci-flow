from decimal import Decimal

from django.test import TestCase

from academy_setup.catalog import COURSES
from academy_setup.domain.setup_file import setup_file_parse
from academy_setup.services.setup import academy_bootstrap
from academy_setup.tests.helpers import setup_bytes, setup_data
from audit.models import AuditEvent
from core.models import Company, User
from core.selectors.rbac import get_role_codes
from core.services.bootstrap import BootstrapError
from core.tests.helpers import make_company
from courses.models import Course
from shared.domain.errors import DomainError
from trainers.models import Trainer, TrainerAssignment
from trainers.selectors.trainers import trainer_missing_identity

PASSWORD = 'Test-password-42'


def parsed(data=None):
    return setup_file_parse(setup_bytes(data), course_codes=set(COURSES))


class AcademyBootstrapTests(TestCase):
    def test_creates_everything(self):
        summary = academy_bootstrap(setup=parsed(), password=PASSWORD)

        self.assertEqual((summary.courses, summary.trainers, summary.incomplete_trainers, summary.assignments),
                         (17, 3, 2, 3))
        self.assertEqual(summary.company.representative_name, 'Тест Представител')
        for user in User.objects.all():
            self.assertEqual(get_role_codes(user), ['ACCOUNTANT', 'ADMIN'])
            self.assertTrue(user.check_password(PASSWORD))
        self.assertEqual(set(Course.objects.values_list('status', flat=True)), {'DRAFT'})
        self.assertEqual(set(TrainerAssignment.objects.values_list('status', flat=True)), {'DRAFT'})
        self.assertEqual(TrainerAssignment.objects.get(course__catalog_code='11-WEB').trainer.first_name, 'Анна')

    def test_prices(self):
        academy_bootstrap(setup=parsed(), password=PASSWORD)

        web = Course.objects.get(catalog_code='11-WEB')
        self.assertEqual(web.standard_price, Decimal('276.00'))
        self.assertIn('Наведнъж: 259.00 EUR', web.notes)
        self.assertEqual(sorted(Course.objects.filter(standard_price=None).values_list('catalog_code', flat=True)),
                         ['01-PYTHON', '16-MATH5IND', '17-MATH6IND'])

    def test_trainer_without_identity_shows_what_is_missing(self):
        academy_bootstrap(setup=parsed(), password=PASSWORD)

        self.assertEqual(trainer_missing_identity(trainer=Trainer.objects.get(first_name='Анна')),
                         ['personal_id', 'payout_iban', 'address'])
        self.assertEqual(trainer_missing_identity(trainer=Trainer.objects.get(first_name='Борис')), [])

    def test_audited_without_personal_data(self):
        academy_bootstrap(setup=parsed(), password=PASSWORD)

        events = AuditEvent.objects.all()
        self.assertEqual(events.filter(action='COURSE_CREATED').count(), 17)
        self.assertEqual(events.filter(action='USER_CREATED').count(), 1)  # the second user; the first has no actor
        stored = str(list(events.values_list('before_json', 'after_json', 'metadata_json')))
        self.assertNotIn('@example.test', stored)

    def test_refuses_when_a_company_exists(self):
        make_company()
        with self.assertRaises(BootstrapError):
            academy_bootstrap(setup=parsed(), password=PASSWORD)
        self.assertFalse(Course.objects.exists())

    def test_all_or_nothing(self):
        data = setup_data()
        # Valid as a file, refused by the service at the last trainer.
        data['trainers'][2] |= {**{k: data['trainers'][1][k] for k in ('address', 'personal_id_type', 'payout_iban')},
                                'personal_id': data['trainers'][1]['personal_id']}
        setup = parsed_unchecked(data)
        with self.assertRaises(DomainError):
            academy_bootstrap(setup=setup, password=PASSWORD)
        self.assertFalse(Company.objects.exists())
        self.assertFalse(User.objects.exists())


def parsed_unchecked(data):
    """Two trainers with the same personal number: the file check would stop this, so join two valid files."""
    import dataclasses
    second = setup_data()
    second['trainers'] = [data['trainers'][2]]
    first = parsed()
    return dataclasses.replace(first, trainers=(*first.trainers[:2], *parsed(second).trainers))
