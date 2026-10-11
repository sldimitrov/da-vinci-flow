"""Enrollment read queries, limited to the user's company."""
from participants.domain.enrollment_flow import activation_blockers
from participants.domain.payments import AllocationRow, InstallmentRow, payment_state
from participants.models import Enrollment, PaymentPlan
from shared.domain.dates import business_today


def list_enrollments(user, *, course_id=None, participant_id=None, status=None):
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
    return enrollments.order_by('-created_at', 'code')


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
