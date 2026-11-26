"""Enrollment read queries, limited to the user's company."""
from django.db.models import Q

from participants.domain.enrollment_flow import activation_blockers
from participants.domain.payments import AllocationRow, InstallmentRow, payment_state
from participants.models import Enrollment, PaymentPlan
from shared.domain.dates import business_today


def list_enrollments(user, *, course_id=None, participant_id=None, status=None, q=None,
                     payment_status=None, overdue=None):
    """Enrollments of the company, newest first.

    q: every word must match the enrollment code, the participant's name/code or the course's code/name.
    payment_status / overdue are derived from the payment plan (spec 08 §12, "derived filter"), so
    with either of them the result is a list filtered in Python rather than a queryset.
    """
    enrollments = (Enrollment.objects.filter(company=user.company)
                   .select_related('course', 'participant', 'payer', 'payment_plan')
                   # Payment state is computed per row: load everything it needs in bulk.
                   .prefetch_related('payment_plan__installments', 'allocations'))
    if course_id:
        enrollments = enrollments.filter(course_id=course_id)
    if participant_id:
        enrollments = enrollments.filter(participant_id=participant_id)
    if status:
        enrollments = enrollments.filter(status=status)
    for word in (q or '').split():
        enrollments = enrollments.filter(
            Q(code__icontains=word) | Q(participant__first_name__icontains=word)
            | Q(participant__last_name__icontains=word) | Q(participant__code__icontains=word)
            | Q(course__code__icontains=word) | Q(course__name__icontains=word)
        )
    enrollments = enrollments.order_by('-created_at', 'code')
    if payment_status is None and overdue is None:
        return enrollments
    today = business_today()
    rows = []
    for enrollment in enrollments:
        payments = get_payments(enrollment, today)
        if payment_status and payments.status != payment_status:
            continue
        if overdue is not None and payments.is_overdue != overdue:
            continue
        rows.append(enrollment)
    return rows


def get_enrollment(user, enrollment_id):
    return (Enrollment.objects.filter(company=user.company, pk=enrollment_id)
            .select_related('course', 'participant', 'payer', 'payment_plan')
            .prefetch_related('payment_plan__installments', 'allocations')
            .first())


def get_plan(enrollment):
    return PaymentPlan.objects.filter(enrollment=enrollment).prefetch_related('installments').first()


def blockers_for(enrollment):
    """What still prevents activating this enrollment (empty list = ready)."""
    plan = get_plan(enrollment)
    return activation_blockers(
        enrollment_status=enrollment.status,
        course_status=enrollment.course.status,
        participant_status=enrollment.participant.status,
        agreed_price=enrollment.agreed_price,
        plan_total=plan.total_amount if plan else None,
        installment_amounts=[i.amount for i in plan.installments.all()] if plan else [],
    )


def get_payments(enrollment, today=None):
    """Paid / outstanding / overdue and the state of each installment.

    Uses prefetched installments and allocations when available.
    """
    plan = enrollment.payment_plan if _has_plan(enrollment) else None
    installments = [
        InstallmentRow(i.id, i.sequence_no, i.due_date, i.amount) for i in plan.installments.all()
    ] if plan else []
    allocations = [
        AllocationRow(a.id, a.installment_id, a.kind, a.amount, a.received_on, a.reverses_allocation_id)
        for a in enrollment.allocations.all()
    ]
    return payment_state(installments, allocations, today or business_today(), enrollment.agreed_price)


def _has_plan(enrollment):
    try:
        return enrollment.payment_plan is not None
    except PaymentPlan.DoesNotExist:
        return False
