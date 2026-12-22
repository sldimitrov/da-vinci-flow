"""Trainer read queries, always limited to the user's own company (spec 06 §4)."""
from uuid import UUID

from django.db.models import Q, QuerySet

from core.models import User
from trainers.models import Trainer

# ?sort= values the list accepts (spec 08 §12); '-' means descending.
SORT_FIELDS = {'code', 'last_name', 'created_at'}
DEFAULT_SORT = 'last_name'


def trainer_list(*, user: User, filters: dict | None = None) -> QuerySet[Trainer]:
    """filters: status, q (code, name or email; every word must match), sort."""
    filters = filters or {}
    trainers = Trainer.objects.filter(company=user.company)
    if filters.get('status'):
        trainers = trainers.filter(status=filters['status'])
    for word in (filters.get('q') or '').split():
        trainers = trainers.filter(
            Q(code__icontains=word) | Q(first_name__icontains=word) | Q(middle_name__icontains=word)
            | Q(last_name__icontains=word) | Q(email__icontains=word)
        )
    sort = filters.get('sort')
    sort = sort if sort and sort.lstrip('-') in SORT_FIELDS else DEFAULT_SORT
    # code as tie-breaker: a stable order for pagination.
    return trainers.order_by(sort, 'code')


def trainer_get(*, user: User, trainer_id: UUID) -> Trainer | None:
    """The trainer, or None if it doesn't exist in the user's company (no information leak)."""
    return Trainer.objects.filter(company=user.company, pk=trainer_id).first()


IDENTITY_FIELDS = ['personal_id', 'payout_iban', 'address']


def trainer_missing_identity(*, trainer: Trainer) -> list[str]:
    """Which of the personal number, IBAN and address are still empty (trainers created before they were
    required, or by `trainer_create_incomplete`)."""
    return [field for field in IDENTITY_FIELDS if not getattr(trainer, field)]
