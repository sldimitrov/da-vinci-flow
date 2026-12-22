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
from legal.domain.choices import RuleSetStatus
from legal.models import LegalRuleSet
from legal.services.rule_sets import rule_set_activate
from participants.domain.choices import PayerMode
from participants.selectors.enrollments import get_payments
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.services.participants import create_participant, create_payer
from participants.services.payments import close_enrollment, confirm_payments
from shared.domain.dates import business_today
from trainers.services.acceptances import acceptance_finalize, acceptance_start
from trainers.services.assignments import (
    assignment_activate,
    assignment_complete,
    assignment_contract_prepare,
    assignment_create,
)
from trainers.services.calculations import calculation_approve, calculation_create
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

    _activate_legal_rules(admin)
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
    # ADR-0002 order: run the course → complete → accept → calculate → contract. Each step is on the
    # dashboard once. Modules have their own service period inside the course; shares add up to 100%.
    _assign(admin, anna, python, steps='active', share='80', today=today, declare='confirmed')
    _assign(admin, svetla, python, steps='completed', share='20', today=today, label='Модул 1: Основи',
            period=(0, 40))                                                                  # → "За приемане"
    _assign(admin, dimitar, robotics, steps='draft', share='75', today=today, declare='draft')  # → "За активиране"
    _assign(admin, hristo, robotics, steps='active', share='25', today=today, label='Модул: Сензори',
            period=(0, 35))                                                                  # → "За приключване"
    # Both web trainers exist before the fee is calculated, so their shares add up to 100%.
    _assign(admin, milena, web, steps='accepted', share='30', today=today, label='Гост лектор',
            declare='confirmed')                                                             # → "За изчисляване"
    _assign(admin, hristo, web, steps='contract', share='70', today=today, declare='confirmed')  # → "Договор за подпис"
    _assign(admin, svetla, scratch, steps='draft', share='100', today=today)
    _assign(admin, milena, maths, steps='draft', share='100', today=today)

    return DemoSummary(company=company, admin=admin, courses=len(courses), participants=len(people),
                       enrollments=enrollments, trainers=len(trainers), assignments=8)


def _activate_legal_rules(user):
    """The demo uses the seeded 2026 values (legal migration 0002) as they are. In a real company the
    accountant reviews and activates them on "Правни правила" (#14)."""
    for draft in LegalRuleSet.objects.filter(status=RuleSetStatus.DRAFT, code__startswith='BG-CIVIL-2026'):
        if not LegalRuleSet.objects.filter(code=draft.code, status=RuleSetStatus.ACTIVE).exists():
            rule_set_activate(user=user, rule_set_id=draft.id)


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


STEPS = ['draft', 'active', 'completed', 'accepted', 'contract']


def _assign(user, trainer, course, *, steps, share, today, label=None, period=None, declare=None):
    """An assignment taken up to `steps` through the real commands (the admin also has the accountant role).

    period: (first day, last day) offsets from the course start, for a module shorter than the course.
    declare: 'confirmed' or 'draft' insurance declaration.
    """
    start, end = course.start_date, course.end_date
    if period:
        start, end = (course.start_date + datetime.timedelta(days=offset) for offset in period)
    assignment = assignment_create(user=user, trainer_id=trainer.id, course_id=course.id, assignment_label=label,
                                   service_start_date=start, service_end_date=end, fee_share_percent=D(share))
    if declare:
        _declare(user, assignment, today, confirm=declare == 'confirmed')
    reached = STEPS.index(steps)
    if reached >= 1:
        assignment_activate(user=user, assignment_id=assignment.id)
    if reached >= 2:
        assignment_complete(user=user, assignment_id=assignment.id)
    if reached >= 3:
        acceptance = acceptance_start(user=user, assignment_id=assignment.id)
        acceptance_finalize(user=user, acceptance_id=acceptance.id, result='ACCEPTED',
                            acceptance_date=min(end + datetime.timedelta(days=3), today),
                            delivered_volume='32 учебни часа, 16 занятия',
                            activities='Проведени занятия по програмата; финален проект на курсистите.')
    if reached >= 4:
        # 50% of what the participants paid, times this trainer's share.
        # From the seed's own "today": the legal rules are looked up by this date.
        calculation = calculation_create(user=user, assignment_id=assignment.id,
                                         planned_payment_date=today + datetime.timedelta(days=14))
        calculation_approve(user=user, calculation_id=calculation.id)
        assignment_contract_prepare(user=user, assignment_id=assignment.id, payment_due_days=14)
    return assignment


def _declare(user, assignment, today, *, confirm):
    """The trainer's declaration: insured elsewhere (employment contract) in the first month only."""
    declaration = declaration_create(user=user, assignment_id=assignment.id)
    months = [m.period_month for m in declaration.months.all()]
    if confirm:
        declaration_update(user=user, declaration_id=declaration.id, data={
            'declared_at': min(assignment.service_start_date, today), 'declared_place': 'София',
            'self_insured': False, 'q4_withholding_requested': True,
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
