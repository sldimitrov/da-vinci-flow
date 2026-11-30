"""Fee calculation reads (UC-B7): the live preview and the stored versions."""
import datetime
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from core.models import User
from participants.selectors.revenue import course_revenue_received
from shared.domain.dates import business_today
from trainers.domain.choices import CalculationStatus, DeclarationStatus
from trainers.domain.fee_rules import suggested_gross
from trainers.domain.net_fee import NetFeeBlocked, net_fee_calculate
from trainers.domain.net_fee_breakdown import net_fee_rows, net_fee_snapshot
from trainers.selectors.net_fee_inputs import net_fee_input

# Until payouts exist, the planned payment date defaults to the contract's usual payment term.
DEFAULT_PAYMENT_DAYS = 14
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


@dataclass(frozen=True)
class NetPreview:
    """The net breakdown if the fee were calculated now with the default payment date (nothing stored)."""

    payment_date: datetime.date
    rows: dict | None          # net_fee_rows(), or None when blocked
    blockers: list[str]


def fee_net_preview(*, assignment: TrainerAssignment, gross: Decimal) -> NetPreview:
    payment_date = business_today() + datetime.timedelta(days=DEFAULT_PAYMENT_DAYS)
    declaration = assignment.declarations.filter(status=DeclarationStatus.CONFIRMED).first()
    if declaration is None:
        return NetPreview(payment_date=payment_date, rows=None, blockers=['DECLARATION_NOT_CONFIRMED'])
    try:
        result = net_fee_calculate(net_fee_input(assignment=assignment, declaration=declaration, gross=gross,
                                                 payment_date=payment_date))
    except NetFeeBlocked as blocked:
        return NetPreview(payment_date=payment_date, rows=None, blockers=blocked.codes)
    return NetPreview(payment_date=payment_date, rows=net_fee_rows(net_fee_snapshot(result)), blockers=[])


def calculation_rows(*, calculation: FeeCalculation) -> dict | None:
    """The stored breakdown exactly as calculated; None for a gross-only calculation from before ADR-0003."""
    net = calculation.details_snapshot.get('net')
    return net_fee_rows(net) if net else None


def calculation_current(*, assignment: TrainerAssignment) -> FeeCalculation | None:
    """The approved calculation if there is one, else the open draft (voided drafts are history)."""
    return (assignment.calculations.filter(status__in=[CalculationStatus.APPROVED, CalculationStatus.DRAFT])
            .order_by('-version_no').first())


def calculation_approved(*, assignment: TrainerAssignment) -> FeeCalculation | None:
    return assignment.calculations.filter(status=CalculationStatus.APPROVED).first()


def calculation_get(*, user: User, calculation_id: UUID) -> FeeCalculation | None:
    return (FeeCalculation.objects.filter(assignment__company=user.company, pk=calculation_id)
            .select_related('assignment').first())
