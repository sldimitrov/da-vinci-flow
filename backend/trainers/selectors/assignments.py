"""Assignment read queries, always limited to the user's own company (spec 06 §4)."""
import datetime
from decimal import Decimal
from uuid import UUID

from django.db.models import OuterRef, QuerySet, Subquery, Sum
from django.db.models.functions import Coalesce

from core.models import User
from shared.domain.dates import business_today
from trainers.domain.assignment_flow import LIVE_STATUSES, AssignmentFacts
from trainers.domain.choices import CalculationStatus, DeclarationStatus
from trainers.models import FeeCalculation, TrainerAssignment, TrainerContract


def _latest_contract(field: str) -> Subquery:
    return Subquery(TrainerContract.objects.filter(assignment=OuterRef('pk'))
                    .order_by('-version_no').values(field)[:1])


def _approved_calculation(field: str) -> Subquery:
    return Subquery(FeeCalculation.objects.filter(assignment=OuterRef('pk'), status=CalculationStatus.APPROVED)
                    .values(field)[:1])


def assignment_list(*, user: User, filters: dict | None = None) -> QuerySet[TrainerAssignment]:
    """filters: status, course_id, trainer_id. Each row carries the fee: the latest contract's, or the
    approved calculation's before a contract exists."""
    filters = filters or {}
    assignments = (TrainerAssignment.objects.filter(company=user.company)
                   .select_related('trainer', 'course')
                   .annotate(gross_fee=Coalesce(_latest_contract('gross_fee'), _approved_calculation('gross_amount')),
                             fee_currency=Coalesce(_latest_contract('currency'), _approved_calculation('currency'))))
    if filters.get('status'):
        assignments = assignments.filter(status=filters['status'])
    if filters.get('course_id'):
        assignments = assignments.filter(course_id=filters['course_id'])
    if filters.get('trainer_id'):
        assignments = assignments.filter(trainer_id=filters['trainer_id'])
    # Newest service periods first, then a stable order for pagination.
    return assignments.order_by('-service_start_date', 'code')


def assignment_get(*, user: User, assignment_id: UUID) -> TrainerAssignment | None:
    """The assignment, or None if it doesn't exist in the user's company (no information leak)."""
    return (TrainerAssignment.objects.filter(company=user.company, pk=assignment_id)
            .select_related('trainer', 'course').first())


def assignment_contract_current(*, assignment: TrainerAssignment) -> TrainerContract | None:
    """The latest contract version (draft, signed, or the cancelled/terminated one)."""
    return assignment.contracts.order_by('-version_no').first()


def course_fee_shares_total(*, course_id: UUID) -> Decimal:
    """The fee shares of all live assignments on the course (they must add up to 100, ADR-0002)."""
    total = (TrainerAssignment.objects.filter(course_id=course_id, status__in=LIVE_STATUSES)
             .aggregate(total=Sum('fee_share_percent'))['total'])
    return total or Decimal('0')


def assignment_facts(*, assignment: TrainerAssignment, today: datetime.date | None = None) -> AssignmentFacts:
    acceptance = assignment.acceptances.order_by('-version_no').values_list('status', flat=True).first()
    calculation = assignment.calculations.order_by('-version_no').values_list('status', flat=True).first()
    return AssignmentFacts(
        status=assignment.status, service_start_date=assignment.service_start_date,
        today=today or business_today(),
        acceptance_status=acceptance,
        calculation_status=calculation,
        declaration_confirmed=assignment.declarations.filter(status=DeclarationStatus.CONFIRMED).exists(),
        course_shares_total=course_fee_shares_total(course_id=assignment.course_id),
    )
