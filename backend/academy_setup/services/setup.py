"""Create the academy's first data through the real service commands (codes, audit and rules included)."""
from dataclasses import dataclass

from django.db import transaction

from academy_setup.catalog import COURSES, CatalogCourse
from academy_setup.domain.setup_file import COMPANY_OPTIONAL, COMPANY_REQUIRED, IDENTITY, AcademySetup
from core.models import Company, User
from core.services.bootstrap import BOOTSTRAP_ROLES, BootstrapError, bootstrap_admin
from core.services.company import company_update
from core.services.users import user_create
from courses.services.courses import create_course
from trainers.services.assignments import assignment_create
from trainers.services.trainers import trainer_create, trainer_create_incomplete

PLACEHOLDER_DATES_NOTE = 'Временни дати — да се уточнят.'


@dataclass(frozen=True)
class SetupSummary:
    company: Company
    users: list[User]
    courses: int
    trainers: int
    incomplete_trainers: int
    assignments: int


@transaction.atomic
def academy_bootstrap(*, setup: AcademySetup, password: str) -> SetupSummary:
    """Company, users, courses, trainers and assignments: all of it or nothing. Only on an empty database.

    Every user gets the same first password and the roles ADMIN and ACCOUNTANT (testing phase).
    """
    if Company.objects.exists():
        raise BootstrapError('A company already exists; nothing was changed.')
    first, *others = setup.users
    company, admin = bootstrap_admin(**{name: setup.company[name] for name in COMPANY_REQUIRED},
                                     email=first['email'], full_name=first['full_name'], password=password)
    details = {name: setup.company[name] for name in COMPANY_OPTIONAL if setup.company[name]}
    if details:
        company = company_update(user=admin, data=details)
    users = [admin] + [user_create(actor=admin, company=company, password=password, role_codes=BOOTSTRAP_ROLES, **user)
                       for user in others]

    courses = {code: create_course(user=admin, catalog_code=code, name=course.name, start_date=setup.course_start,
                                   end_date=setup.course_end, currency=company.default_currency,
                                   standard_price=course.installment_price, notes=_course_notes(course))
               for code, course in COURSES.items()}

    assignments = 0
    for entry in setup.trainers:
        if entry.has_identity:
            trainer = trainer_create(user=admin, **entry.fields)
        else:
            trainer = trainer_create_incomplete(
                user=admin, **{name: value for name, value in entry.fields.items() if name not in IDENTITY})
        for code in entry.courses:
            assignment_create(user=admin, trainer_id=trainer.id, course_id=courses[code].id)
            assignments += 1

    return SetupSummary(company=company, users=users, courses=len(courses), trainers=len(setup.trainers),
                        incomplete_trainers=sum(not t.has_identity for t in setup.trainers), assignments=assignments)


def _course_notes(course: CatalogCourse) -> str:
    if course.installment_price is None:
        return f'{PLACEHOLDER_DATES_NOTE}\nЦената да се уточни.'
    return (f'{PLACEHOLDER_DATES_NOTE}\nЦена на вноски: {course.installment_price} EUR. '
            f'Наведнъж: {course.one_time_price} EUR.')
