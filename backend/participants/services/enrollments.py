"""Enrollment commands (spec 04 §6): create a DRAFT, set its price, set its
payment plan (both changeable while DRAFT), then activate."""
from decimal import Decimal

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from audit.services.record import record_audit
from core.services.codes import next_code
from courses.models import Course
from participants.domain.choices import EnrollmentStatus, ParticipantStatus, PayerMode, PlanType
from participants.domain.enrollment_flow import ENROLLABLE_COURSE_STATUSES
from participants.domain.installments import is_equal_split, propose_monthly_schedule
from participants.models import Enrollment, Installment, Participant, Payer, PaymentPlan
from participants.selectors.enrollments import blockers_for
from shared.domain.errors import DomainError

# What the UI offers: pay once, or monthly. Stored as ONE_TIME / FIXED_INSTALLMENTS / CUSTOM.
ONE_TIME = 'ONE_TIME'
INSTALLMENTS = 'INSTALLMENTS'


def _not_found():
    return DomainError('NOT_FOUND', 'Not found.', http_status=404)


def _validation(code, message, field=None):
    details = {'field': field} if field else None
    return DomainError(code, message, details=details, http_status=422)


@transaction.atomic
def create_enrollment(*, user, course_id, participant_id, payer_mode=PayerMode.SELF, payer_id=None,
                      invoice_requested=False):
    """Enroll a participant in a course as a DRAFT (price and plan come next)."""
    course = Course.objects.filter(company=user.company, pk=course_id).first()
    participant = Participant.objects.filter(company=user.company, pk=participant_id).first()
    if course is None or participant is None:
        raise _not_found()
    if course.status not in ENROLLABLE_COURSE_STATUSES:
        raise DomainError('COURSE_NOT_OPEN', 'The course does not accept enrollments.',
                          details={'course_status': course.status})
    if participant.status != ParticipantStatus.ACTIVE:
        raise DomainError('PARTICIPANT_NOT_ACTIVE', 'The participant is archived.')

    payer = None
    if payer_mode == PayerMode.EXTERNAL:
        payer = Payer.objects.filter(company=user.company, pk=payer_id).first()
        if payer is None:
            raise _validation('PAYER_REQUIRED', 'Choose who pays.', field='payer_id')
    elif payer_id:
        raise _validation('PAYER_NOT_ALLOWED', 'A payer is only used when someone else pays.', field='payer_id')

    already = Enrollment.objects.filter(course=course, participant=participant).exclude(
        status=EnrollmentStatus.CANCELLED).exists()
    if already:
        raise DomainError('ALREADY_ENROLLED', 'The participant is already enrolled in this course.')

    enrollment = Enrollment.objects.create(
        company=user.company,
        code=next_code(user.company, 'ENR'),
        course=course,
        participant=participant,
        payer_mode=payer_mode,
        payer=payer,
        currency=course.currency,
        invoice_requested=invoice_requested,
        created_by=user,
    )
    record_audit(actor=user, action='ENROLLMENT_CREATED', resource=enrollment, after={
        'code': enrollment.code, 'course': str(course.id), 'participant': str(participant.id),
        'payer_mode': payer_mode, 'status': enrollment.status,
    })
    return enrollment


def _lock_draft(user, enrollment_id):
    enrollment = (Enrollment.objects.select_for_update().select_related('course')
                  .filter(company=user.company, pk=enrollment_id).first())
    if enrollment is None:
        raise _not_found()
    if enrollment.status != EnrollmentStatus.DRAFT:
        raise DomainError('ENROLLMENT_NOT_DRAFT', 'Only a draft enrollment can be changed.',
                          details={'current_state': enrollment.status})
    return enrollment


def _touch(enrollment, user):
    Enrollment.objects.filter(pk=enrollment.pk).update(
        updated_at=timezone.now(), updated_by=user, lock_version=F('lock_version') + 1)


@transaction.atomic
def set_price(*, user, enrollment_id, list_price, discount_amount=Decimal('0')):
    """Set the price for how this participant pays (typed in, spec 04 §7.1).

    agreed_price = list_price − discount. Changing the price removes an
    existing payment plan, since its installments no longer add up.
    """
    enrollment = _lock_draft(user, enrollment_id)
    if list_price < 0:
        raise _validation('INVALID_PRICE', 'The price cannot be negative.', field='list_price')
    if discount_amount < 0 or discount_amount > list_price:
        raise _validation('INVALID_DISCOUNT', 'The discount must be between 0 and the price.', field='discount_amount')

    before = {'list_price': _money(enrollment.list_price_snapshot), 'discount_amount': _money(enrollment.discount_amount),
              'agreed_price': _money(enrollment.agreed_price)}
    enrollment.list_price_snapshot = list_price
    enrollment.discount_amount = discount_amount
    enrollment.agreed_price = list_price - discount_amount
    enrollment.save(update_fields=['list_price_snapshot', 'discount_amount', 'agreed_price'])
    plan_removed = PaymentPlan.objects.filter(enrollment=enrollment).delete()[0] > 0
    _touch(enrollment, user)

    record_audit(actor=user, action='ENROLLMENT_PRICE_SET', resource=enrollment, before=before,
                 after={'list_price': _money(list_price), 'discount_amount': _money(discount_amount),
                        'agreed_price': _money(enrollment.agreed_price)},
                 metadata={'payment_plan_removed': True} if plan_removed else None)
    enrollment.refresh_from_db()
    return enrollment


@transaction.atomic
def set_payment_plan(*, user, enrollment_id, option, installments=None):
    """Create or replace the payment plan.

    option ONE_TIME: one payment of the agreed price (due on the course start
    unless a date is given). option INSTALLMENTS: the given installments, or
    without them a proposal of one per course month. Installments must add up
    to the agreed price.
    """
    enrollment = _lock_draft(user, enrollment_id)
    if enrollment.agreed_price is None:
        raise DomainError('PRICE_MISSING', 'Set the price first.')
    total = enrollment.agreed_price
    if total <= 0:
        raise _validation('INVALID_PRICE', 'A payment plan needs a price above zero.', field='list_price')

    if installments:
        rows = [(i['due_date'], i['amount'], i.get('description')) for i in installments]
    elif option == ONE_TIME:
        rows = [(enrollment.course.start_date, total, None)]
    elif option == INSTALLMENTS:
        rows = [(p.due_date, p.amount, None)
                for p in propose_monthly_schedule(total, enrollment.course.start_date, enrollment.course.end_date)]
    else:
        raise _validation('INVALID_OPTION', 'Choose one-time or monthly payment.', field='option')

    if option == ONE_TIME and len(rows) != 1:
        raise _validation('INVALID_INSTALLMENTS', 'A one-time payment has exactly one installment.', field='installments')
    if any(amount <= 0 for _, amount, _ in rows):
        raise _validation('INVALID_INSTALLMENTS', 'Every installment must be above zero.', field='installments')
    if sum((amount for _, amount, _ in rows), Decimal('0')) != total:
        raise _validation('PLAN_TOTAL_MISMATCH', f'The installments must add up to {total}.', field='installments')

    amounts = [amount for _, amount, _ in rows]
    plan_type = (PlanType.ONE_TIME if option == ONE_TIME
                 else PlanType.FIXED_INSTALLMENTS if is_equal_split(amounts) else PlanType.CUSTOM)

    PaymentPlan.objects.filter(enrollment=enrollment).delete()
    plan = PaymentPlan.objects.create(enrollment=enrollment, plan_type=plan_type, total_amount=total,
                                      currency=enrollment.currency)
    Installment.objects.bulk_create([
        Installment(plan=plan, sequence_no=n, due_date=due, amount=amount, description=description or None)
        for n, (due, amount, description) in enumerate(sorted(rows, key=lambda r: r[0]), start=1)
    ])
    _touch(enrollment, user)
    record_audit(actor=user, action='ENROLLMENT_PAYMENT_PLAN_SET', resource=enrollment, after={
        'plan_type': plan_type, 'total_amount': _money(total), 'installments': len(rows),
    })
    enrollment.refresh_from_db()
    return enrollment


@transaction.atomic
def activate(*, user, enrollment_id):
    """DRAFT → ACTIVE when everything is in place (spec 04 §5.3)."""
    enrollment = _lock_draft(user, enrollment_id)
    blockers = blockers_for(enrollment)
    if blockers:
        raise DomainError('ENROLLMENT_NOT_READY', 'The enrollment is not ready to be activated.',
                          details={'blockers': blockers})
    Enrollment.objects.filter(pk=enrollment.pk).update(status=EnrollmentStatus.ACTIVE)
    _touch(enrollment, user)
    record_audit(actor=user, action='ENROLLMENT_ACTIVATED', resource=enrollment,
                 before={'status': EnrollmentStatus.DRAFT}, after={'status': EnrollmentStatus.ACTIVE})
    enrollment.refresh_from_db()
    return enrollment


def _money(value):
    return None if value is None else str(value)
