"""Payment commands for an ACTIVE enrollment (spec 04 §6, MVP: confirmed by hand).

- confirm_payments: a person marks one or more installments as received.
- reverse_payment: undo a confirmation (mistake), with a reason; history stays.
- close_enrollment: ACTIVE → CLOSED once nothing is left to pay.
"""
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from audit.services.record import record_audit
from participants.domain.choices import AllocationKind, EnrollmentStatus
from participants.domain.payments import InstallmentState, close_blockers
from participants.models import Enrollment, PaymentAllocation
from participants.selectors.enrollments import get_payments
from shared.domain.dates import business_today
from shared.domain.errors import DomainError


def _lock_active(user, enrollment_id):
    # Lock only the enrollment row: the plan join is an outer join, which PostgreSQL can't lock.
    enrollment = (Enrollment.objects.select_for_update(of=('self',))
                  .filter(company=user.company, pk=enrollment_id)
                  .select_related('payment_plan').first())
    if enrollment is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    if enrollment.status != EnrollmentStatus.ACTIVE:
        raise DomainError('ENROLLMENT_NOT_ACTIVE', 'Payments can only be recorded for an active enrollment.',
                          details={'current_state': enrollment.status})
    return enrollment


def _touch(enrollment, user, **fields):
    Enrollment.objects.filter(pk=enrollment.pk).update(
        updated_at=timezone.now(), updated_by=user, lock_version=F('lock_version') + 1, **fields)


@transaction.atomic
def confirm_payments(*, user, enrollment_id, sequence_numbers, received_on=None):
    """Mark whole installments as paid ("paid for X months" = several at once)."""
    enrollment = _lock_active(user, enrollment_id)
    received_on = received_on or business_today()
    if received_on > business_today():
        raise DomainError('RECEIVED_IN_FUTURE', 'The payment date cannot be in the future.',
                          details={'field': 'received_on'}, http_status=422)
    requested = sorted(set(sequence_numbers))
    if not requested:
        raise DomainError('NO_INSTALLMENTS', 'Choose at least one installment.', http_status=422)

    by_number = {s.installment.sequence_no: s for s in get_payments(enrollment).installments}
    unknown = [n for n in requested if n not in by_number]
    already_paid = [n for n in requested if n in by_number and by_number[n].state == InstallmentState.PAID]
    if unknown:
        raise DomainError('UNKNOWN_INSTALLMENT', 'Unknown installment number.', details={'installments': unknown},
                          http_status=422)
    if already_paid:
        raise DomainError('INSTALLMENT_ALREADY_PAID', 'These installments are already paid.',
                          details={'installments': already_paid})

    PaymentAllocation.objects.bulk_create([
        PaymentAllocation(
            enrollment=enrollment, installment_id=by_number[n].installment.id, kind=AllocationKind.INSTALLMENT,
            amount=by_number[n].installment.amount, received_on=received_on, created_by=user,
        )
        for n in requested
    ])
    _touch(enrollment, user)
    total = sum(by_number[n].installment.amount for n in requested)
    record_audit(actor=user, action='ENROLLMENT_PAYMENT_CONFIRMED', resource=enrollment, after={
        'installments': requested, 'amount': str(total), 'received_on': received_on.isoformat(),
    })
    return Enrollment.objects.get(pk=enrollment.pk)


@transaction.atomic
def reverse_payment(*, user, allocation_id, reason):
    """Undo a confirmed payment by adding a REVERSAL (spec 07 §7.5): nothing is deleted."""
    allocation = (PaymentAllocation.objects.select_related('enrollment', 'installment')
                  .filter(enrollment__company=user.company, pk=allocation_id).first())
    if allocation is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    enrollment = _lock_active(user, allocation.enrollment_id)
    if allocation.kind != AllocationKind.INSTALLMENT:
        raise DomainError('NOT_REVERSIBLE', 'Only a payment can be reversed.')
    if PaymentAllocation.objects.filter(reverses_allocation=allocation).exists():
        raise DomainError('ALREADY_REVERSED', 'This payment has already been reversed.')
    reason = (reason or '').strip()
    if not reason:
        raise DomainError('REASON_REQUIRED', 'A reason is required.', details={'field': 'reason'}, http_status=422)

    PaymentAllocation.objects.create(
        enrollment=enrollment, installment=allocation.installment, kind=AllocationKind.REVERSAL,
        amount=allocation.amount, received_on=business_today(), reverses_allocation=allocation, created_by=user,
    )
    _touch(enrollment, user)
    record_audit(actor=user, action='ENROLLMENT_PAYMENT_REVERSED', resource=enrollment,
                 before={'installment': allocation.installment.sequence_no, 'amount': str(allocation.amount),
                         'received_on': allocation.received_on.isoformat()},
                 metadata={'reason': reason})
    return Enrollment.objects.get(pk=enrollment.pk)


@transaction.atomic
def close_enrollment(*, user, enrollment_id):
    """ACTIVE → CLOSED when everything is paid; the audit keeps the final figures."""
    enrollment = _lock_active(user, enrollment_id)
    payments = get_payments(enrollment)
    blockers = close_blockers(enrollment.status, payments)
    if blockers:
        raise DomainError('ENROLLMENT_NOT_CLOSABLE', 'The enrollment cannot be closed yet.',
                          details={'blockers': blockers, 'outstanding': str(payments.outstanding)})
    _touch(enrollment, user, status=EnrollmentStatus.CLOSED)
    record_audit(actor=user, action='ENROLLMENT_CLOSED', resource=enrollment,
                 before={'status': EnrollmentStatus.ACTIVE},
                 after={'status': EnrollmentStatus.CLOSED, 'agreed_price': str(enrollment.agreed_price),
                        'paid': str(payments.paid), 'outstanding': str(payments.outstanding)})
    return Enrollment.objects.get(pk=enrollment.pk)
