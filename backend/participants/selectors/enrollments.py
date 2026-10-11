"""Enrollment read queries, limited to the user's company."""
from participants.domain.enrollment_flow import activation_blockers
from participants.models import Enrollment, PaymentPlan


def list_enrollments(user, *, course_id=None, participant_id=None, status=None):
    enrollments = (Enrollment.objects.filter(company=user.company)
                   .select_related('course', 'participant', 'payer'))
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
            .prefetch_related('payment_plan__installments')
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
