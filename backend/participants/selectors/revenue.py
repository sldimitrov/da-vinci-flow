"""Revenue read models for other areas (Process B fee basis, ADR-0002)."""
from decimal import Decimal

from courses.models import Course
from participants.domain.payments import AllocationRow, received_total
from participants.models import PaymentAllocation


def course_revenue_received(*, course: Course) -> Decimal:
    """Confirmed payments minus reversals over all enrollments of the course, as of now."""
    rows = PaymentAllocation.objects.filter(enrollment__course=course).values_list(
        'id', 'installment_id', 'kind', 'amount', 'received_on', 'reverses_allocation_id')
    return received_total([AllocationRow(*row) for row in rows])
