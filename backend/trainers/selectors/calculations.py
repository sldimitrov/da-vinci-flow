"""Fee calculation reads (UC-B7): the live preview and the stored versions."""
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from core.models import User
from participants.selectors.revenue import course_revenue_received
from trainers.domain.choices import CalculationStatus
from trainers.domain.fee_rules import suggested_gross
from trainers.models import FeeCalculation, TrainerAssignment
from trainers.selectors.assignments import course_fee_shares_total


@dataclass(frozen=True)
class FeePreview:
    """What the fee would be if it were calculated now (nothing stored)."""

    revenue_received: Decimal
    fee_percent: Decimal
    share_percent: Decimal
    course_shares_total: Decimal
    suggested_gross: Decimal
    currency: str


def fee_preview(*, assignment: TrainerAssignment) -> FeePreview:
    revenue = course_revenue_received(course=assignment.course)
    fee_percent = assignment.company.trainer_fee_percent
    share = assignment.fee_share_percent
    return FeePreview(
        revenue_received=revenue, fee_percent=fee_percent, share_percent=share,
        course_shares_total=course_fee_shares_total(course_id=assignment.course_id),
        suggested_gross=suggested_gross(revenue_received=revenue, fee_percent=fee_percent, share_percent=share),
        currency=assignment.course.currency,
    )


def calculation_current(*, assignment: TrainerAssignment) -> FeeCalculation | None:
    """The approved calculation if there is one, else the open draft (voided drafts are history)."""
    return (assignment.calculations.filter(status__in=[CalculationStatus.APPROVED, CalculationStatus.DRAFT])
            .order_by('-version_no').first())


def calculation_approved(*, assignment: TrainerAssignment) -> FeeCalculation | None:
    return assignment.calculations.filter(status=CalculationStatus.APPROVED).first()


def calculation_get(*, user: User, calculation_id: UUID) -> FeeCalculation | None:
    return (FeeCalculation.objects.filter(assignment__company=user.company, pk=calculation_id)
            .select_related('assignment').first())
