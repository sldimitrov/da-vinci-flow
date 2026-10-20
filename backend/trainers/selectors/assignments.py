"""Assignment read queries, always limited to the user's own company (spec 06 §4)."""
import datetime
from uuid import UUID

from django.db.models import OuterRef, QuerySet, Subquery

from core.models import User
from shared.domain.dates import business_today
from trainers.domain.assignment_flow import AssignmentFacts
from trainers.models import TrainerAssignment, TrainerContract


def _latest_contract(field: str) -> Subquery:
    return Subquery(TrainerContract.objects.filter(assignment=OuterRef('pk'))
                    .order_by('-version_no').values(field)[:1])


def assignment_list(*, user: User, filters: dict | None = None) -> QuerySet[TrainerAssignment]:
    """filters: status, course_id, trainer_id. Each row carries the latest contract's fee."""
    filters = filters or {}
    assignments = (TrainerAssignment.objects.filter(company=user.company)
                   .select_related('trainer', 'course')
                   .annotate(gross_fee=_latest_contract('gross_fee'), fee_currency=_latest_contract('currency')))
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


def assignment_facts(*, assignment: TrainerAssignment, today: datetime.date | None = None) -> AssignmentFacts:
    return AssignmentFacts(status=assignment.status, service_start_date=assignment.service_start_date,
                           today=today or business_today())
