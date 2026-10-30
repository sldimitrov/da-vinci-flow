"""A synthetic demo school, created through the real service commands.

Everything goes through the same commands the UI uses, so codes, audit events
and every business rule are real. All names, contacts and addresses are
invented; there are no ЕГН or IBANs. Dates are relative to "today", so the
data always shows overdue installments, running courses and assignments at
different steps.
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal

from django.db import transaction

from core.models import Company, User
from core.rbac import RoleCode
from core.services.rbac import assign_roles
from courses.services.courses import change_status, create_course
from demo_data.synthetic import synthetic_egn, synthetic_iban
from participants.domain.choices import PayerMode
from participants.selectors.enrollments import get_payments
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.services.participants import create_participant, create_payer
from participants.services.payments import close_enrollment, confirm_payments
from shared.domain.dates import business_today
from trainers.services.assignments import (
    assignment_activate,
    assignment_complete,
    assignment_contract_prepare,
    assignment_create,
    contract_sign,
)
from trainers.services.declarations import declaration_confirm, declaration_create, declaration_update
from trainers.services.trainers import trainer_create

DEMO_EIK = '999000777'  # synthetic; marks the demo company
D = Decimal


class DemoAlreadySeeded(Exception):
    pass


@dataclass(frozen=True)
class DemoSummary:
    company: Company
    admin: User
    courses: int
    participants: int
    enrollments: int
    trainers: int
    assignments: int


# (name, start offset days, end offset days, final status)
COURSES = [
    ('Python за деца', -75, 60, 'ACTIVE'),
    ('Роботика с LEGO', -40, 90, 'ACTIVE'),
    ('Уеб дизайн за тийнейджъри', -160, -10, 'COMPLETED'),
    ('Програмиране на игри със Scratch', 14, 130, 'OPEN'),
    ('Математика с код', 45, 160, 'DRAFT'),
    ('Английски за млади програмисти', 20, 100, 'CANCELLED'),
]

FIRST_NAMES = ['Иван', 'Мария', 'Георги', 'Елена', 'Николай', 'Виктория', 'Александър', 'Сияна', 'Петър',
               'Дария', 'Калоян', 'Ема', 'Борис', 'Никол', 'Стефан', 'Рая', 'Мартин', 'Ива', 'Даниел', 'Теодора',
               'Самуил', 'Габриела', 'Владимир', 'Кристина']
LAST_NAMES = ['Петров', 'Иванова', 'Димитров', 'Георгиева', 'Николов', 'Стоянова', 'Христов', 'Тодорова',
              'Колев', 'Ангелова', 'Йорданов', 'Маринова', 'Василев', 'Попова', 'Илиев', 'Костова', 'Атанасов',
              'Русева', 'Пенев', 'Михайлова', 'Цветков', 'Кирилова', 'Славов', 'Банева']
PARENT_FIRST = {'М': ['Мария', 'Елена', 'Десислава', 'Гергана', 'Силвия', 'Надежда'],
                'Б': ['Пламен', 'Красимир', 'Тодор', 'Огнян', 'Румен', 'Валентин']}

TRAINERS = [
    ('Анна', 'Белчева', 'ул. Шипка 12, София'),
    ('Димитър', 'Каменов', 'бул. Мария Луиза 45, Пловдив'),
    ('Светла', 'Радева', 'ул. Опълченска 8, Варна'),
    ('Христо', 'Ненов', 'ул. Цар Симеон 101, София'),
    ('Милена', 'Стойкова', 'ул. Гладстон 3, Бургас'),
]


@transaction.atomic
def demo_seed(*, admin_email: str, admin_password: str, today: datetime.date | None = None) -> DemoSummary:
    today = today or business_today()
    if Company.objects.filter(eik=DEMO_EIK).exists():
        raise DemoAlreadySeeded('The demo company already exists; nothing was changed.')

    company = Company.objects.create(legal_name='Демо Школа Да Винчи ЕООД', eik=DEMO_EIK,
                                     registered_address='ул. Демо 1, 1000 София', default_currency='EUR',
                                     representative_name='Демо Представител', representative_title='Управител',
                                     signing_place='София', notification_email='office@example.test')
    admin = User.objects.create_user(email=admin_email, full_name='Демо Администратор', company=company,
                                     password=admin_password)
    assign_roles(admin, [RoleCode.ADMIN, RoleCode.ACCOUNTANT])

    courses = [_course(admin, today, *spec) for spec in COURSES]
    python, robotics, web, scratch, maths, _ = courses

    people = [_participant(admin, n) for n in range(len(FIRST_NAMES))]
    enrollments = 0
    # Running courses: a mix of one-time and monthly payers, some of them behind.
    for n, (participant, payer) in enumerate(people[:9]):
        _enroll(admin, python, participant, payer, today, monthly=n % 3 != 0, behind=n in (1, 5, 7))
        enrollments += 1
    for n, (participant, payer) in enumerate(people[9:15]):
        _enroll(admin, robotics, participant, payer, today, monthly=n % 2 == 0, behind=n == 2,
                discount=D('20.00') if n == 4 else D('0'))
        enrollments += 1
    # Completed course: everyone paid and the enrollments are closed.
    for participant, payer in people[15:20]:
        enrollment = _enroll(admin, web, participant, payer, today, monthly=True, behind=False)
        close_enrollment(user=admin, enrollment_id=enrollment.id)
        enrollments += 1
    # Upcoming course: two active, two drafts still missing a price or a plan.
    for n, (participant, payer) in enumerate(people[20:24]):
        if n < 2:
            _enroll(admin, scratch, participant, payer, today, monthly=n == 0, behind=False)
        else:
            create_enrollment(user=admin, course_id=scratch.id, participant_id=participant.id,
                              **_payer_args(payer))
        enrollments += 1
    change_status(user=admin, course_id=web.id, action='complete')

    trainers = [trainer_create(user=admin, first_name=f, last_name=l, address=a,
                               email=f'{_latin(f)}.{_latin(l)}@example.test',
                               personal_id_type='EGN', personal_id=synthetic_egn(500 + n),
                               payout_iban=synthetic_iban(500 + n))
                for n, (f, l, a) in enumerate(TRAINERS)]
    anna, dimitar, svetla, hristo, milena = trainers
    anna_python = _assign(admin, anna, python, fee='1800.00', steps='active', today=today)
    dimitar_robotics = _assign(admin, dimitar, robotics, fee='1500.00', steps='signed', today=today)  # "За активиране"
    _assign(admin, svetla, scratch, fee='1200.00', steps='contract', today=today)      # → "Договор за подпис"
    _assign(admin, hristo, web, fee='2000.00', steps='completed', today=today)
    _assign(admin, milena, web, fee='600.00', steps='active', today=today, label='Гост лектор')  # → "За приключване"
    _assign(admin, milena, maths, fee='1400.00', steps='draft', today=today)
    _declare(admin, anna_python, today, confirm=True)
    _declare(admin, dimitar_robotics, today, confirm=False)  # a draft still missing answers

    return DemoSummary(company=company, admin=admin, courses=len(courses), participants=len(people),
                       enrollments=enrollments, trainers=len(trainers), assignments=6)


def _course(user, today, name, start, end, final):
    course = create_course(user=user, name=name, start_date=today + datetime.timedelta(days=start),
                           end_date=today + datetime.timedelta(days=end), currency='EUR',
                           standard_price=D('299.00'))
    path = {'DRAFT': [], 'OPEN': ['open'], 'ACTIVE': ['open', 'start'],
            'COMPLETED': ['open', 'start'],  # completed after its enrollments are in
            'CANCELLED': ['cancel']}[final]
    for action in path:
        change_status(user=user, course_id=course.id, action=action,
                      reason='Недостатъчно записани' if action == 'cancel' else None)
    return course


def _participant(user, n):
    first, last = FIRST_NAMES[n], LAST_NAMES[n]
    participant = create_participant(user=user, first_name=first, last_name=last)
    if n % 4 == 3:
        return participant, None  # a few pay for themselves
    parent_gender = 'М' if n % 2 == 0 else 'Б'
    parent_first = PARENT_FIRST[parent_gender][n % 6]
    family = last[:-1] if last.endswith('а') else last          # "Иванова" → "Иванов"
    parent_last = f'{family}а' if parent_gender == 'М' else family
    role = 'майка' if parent_gender == 'М' else 'баща'
    payer = create_payer(user=user, display_name=f'{parent_first} {parent_last} ({role})',
                         phone=f'+35988{n:07d}', email=f'parent{n + 1}@example.test')
    return participant, payer


def _payer_args(payer):
    return {'payer_mode': PayerMode.EXTERNAL, 'payer_id': payer.id} if payer else {}


def _enroll(user, course, participant, payer, today, *, monthly, behind, discount=D('0')):
    """An ACTIVE enrollment; installments due by today are paid, unless `behind` (the last one stays open)."""
    enrollment = create_enrollment(user=user, course_id=course.id, participant_id=participant.id,
                                   **_payer_args(payer))
    set_price(user=user, enrollment_id=enrollment.id, list_price=D('316.00') if monthly else D('299.00'),
              discount_amount=discount)
    set_payment_plan(user=user, enrollment_id=enrollment.id, option='INSTALLMENTS' if monthly else 'ONE_TIME')
    enrollment = activate(user=user, enrollment_id=enrollment.id)

    due = [s.installment for s in get_payments(enrollment, today).installments if s.installment.due_date <= today]
    if behind and due:
        due = due[:-1]
    for installment in due:
        received = min(installment.due_date + datetime.timedelta(days=2), today)
        confirm_payments(user=user, enrollment_id=enrollment.id, sequence_numbers=[installment.sequence_no],
                         received_on=received)
    if course.end_date < today:  # a finished course: pay what's left so it can be closed
        rest = [s.installment.sequence_no for s in get_payments(enrollment, today).installments
                if s.state != 'PAID']
        if rest:
            confirm_payments(user=user, enrollment_id=enrollment.id, sequence_numbers=rest,
                             received_on=course.end_date)
    return enrollment


def _assign(user, trainer, course, *, fee, steps, today, label=None):
    assignment = assignment_create(user=user, trainer_id=trainer.id, course_id=course.id, assignment_label=label)
    if steps == 'draft':
        return assignment
    contract = assignment_contract_prepare(user=user, assignment_id=assignment.id, gross_fee=D(fee),
                                           payment_due_days=14)
    if steps == 'contract':
        return assignment
    contract_sign(user=user, contract_id=contract.id,
                  signed_on=min(course.start_date - datetime.timedelta(days=7), today))
    if steps == 'signed':
        return assignment
    assignment_activate(user=user, assignment_id=assignment.id)
    if steps == 'completed':
        assignment_complete(user=user, assignment_id=assignment.id)
    return assignment


def _declare(user, assignment, today, *, confirm):
    """The trainer's declaration: insured elsewhere (employment contract) in the first month only."""
    declaration = declaration_create(user=user, assignment_id=assignment.id)
    months = [m.period_month for m in declaration.months.all()]
    if confirm:
        declaration_update(user=user, declaration_id=declaration.id, data={
            'declared_at': min(assignment.service_start_date, today), 'declared_place': 'София',
            'self_insured': False, 'pensioner': False, 'q4_withholding_requested': True,
        }, months=[{'period_month': month, 'insured_on_other_ground': index == 0,
                    'other_ground_basis': 'трудов договор' if index == 0 else None,
                    'other_insurable_income': D('1450.00') if index == 0 else None,
                    'max_income_declared_reached': False if index == 0 else None}
                   for index, month in enumerate(months)])
        declaration_confirm(user=user, declaration_id=declaration.id)
    else:
        declaration_update(user=user, declaration_id=declaration.id, data={'self_insured': False},
                           months=[{'period_month': months[0], 'insured_on_other_ground': False}])


_LATIN = dict(zip('абвгдежзийклмнопрстуфхцчшщъьюя',
                  ['a', 'b', 'v', 'g', 'd', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r', 's', 't',
                   'u', 'f', 'h', 'ts', 'ch', 'sh', 'sht', 'a', 'y', 'yu', 'ya']))


def _latin(text: str) -> str:
    return ''.join(_LATIN.get(c, c) for c in text.lower())
