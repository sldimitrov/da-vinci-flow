"""Acceptance reads (UC-B6)."""
from uuid import UUID

from core.models import User
from trainers.models import Acceptance, TrainerAssignment


def acceptance_current(*, assignment: TrainerAssignment) -> Acceptance | None:
    """The latest acceptance version (draft, accepted or rejected)."""
    return assignment.acceptances.order_by('-version_no').first()


def acceptance_get(*, user: User, acceptance_id: UUID) -> Acceptance | None:
    return (Acceptance.objects.filter(assignment__company=user.company, pk=acceptance_id)
            .select_related('assignment__trainer', 'assignment__course', 'assignment__company').first())
