"""The audit trail, read-only and limited to the user's company (spec 12 §11.3 Audit Explorer)."""
import datetime
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import OuterRef, QuerySet, Subquery

from audit.models import AuditEvent
from core.models import User


def audit_event_list(*, user: User, filters: dict | None = None) -> QuerySet[AuditEvent]:
    """filters: actions (list), resource_type, resource_id, actor_id, date_from, date_to (business-day dates,
    inclusive). Each row carries the actor's name (`actor_name`, null for a system job)."""
    filters = filters or {}
    events = AuditEvent.objects.filter(company=user.company).annotate(
        actor_name=Subquery(User.objects.filter(pk=OuterRef('actor_id')).values('full_name')[:1]))
    if filters.get('actions'):
        events = events.filter(action__in=filters['actions'])
    for field in ('resource_type', 'resource_id', 'actor_id'):
        if filters.get(field):
            events = events.filter(**{field: filters[field]})
    if filters.get('date_from'):
        events = events.filter(occurred_at__gte=_start_of(filters['date_from']))
    if filters.get('date_to'):
        events = events.filter(occurred_at__lt=_start_of(filters['date_to'] + datetime.timedelta(days=1)))
    return events.order_by('-occurred_at', '-id')


def _start_of(day: datetime.date) -> datetime.datetime:
    """Midnight of the company's calendar day (BUSINESS_TIME_ZONE), as stored timestamps are UTC."""
    return datetime.datetime.combine(day, datetime.time.min, tzinfo=ZoneInfo(settings.BUSINESS_TIME_ZONE))
