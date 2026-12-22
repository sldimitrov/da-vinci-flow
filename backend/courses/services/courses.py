"""Course commands: create and status changes. Each runs in one transaction
together with its audit event."""
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from audit.services.record import record_audit, snapshot
from core.services.codes import next_code
from courses.domain.status_flow import TRANSITIONS
from courses.models import Course
from shared.domain.errors import DomainError

CODE_PREFIX = 'CRS'

# Fields copied into the audit trail (nothing secret on a course).
AUDIT_FIELDS = ['code', 'catalog_code', 'name', 'start_date', 'end_date', 'standard_price', 'currency', 'status', 'notes']


@transaction.atomic
def create_course(*, user, name, start_date, end_date, currency, standard_price=None, notes=None,
                  catalog_code=None):
    """Create a DRAFT course in the user's company with the next CRS code."""
    if end_date < start_date:
        raise DomainError(
            'COURSE_INVALID_DATES', 'The end date must be on or after the start date.',
            details={'start_date': start_date.isoformat(), 'end_date': end_date.isoformat()}, http_status=422,
        )
    course = Course.objects.create(
        company=user.company,
        code=next_code(user.company, CODE_PREFIX, year=start_date.year),
        catalog_code=catalog_code or None,
        name=name,
        start_date=start_date,
        end_date=end_date,
        currency=currency.upper(),
        standard_price=standard_price,
        notes=notes or None,
        created_by=user,
    )
    record_audit(actor=user, action='COURSE_CREATED', resource=course, after=snapshot(course, AUDIT_FIELDS))
    return course


@transaction.atomic
def change_status(*, user, course_id, action, reason=None):
    """Apply one status transition (open, start, complete, cancel, archive).

    The caller has already checked the user's permission for this action; the
    course is looked up within the user's company only.
    """
    transition = TRANSITIONS.get(action)
    if transition is None:
        raise DomainError('COURSE_UNKNOWN_ACTION', f'Unknown course action "{action}".', http_status=404)

    # Row lock: two people clicking at the same time can't both apply a transition.
    course = Course.objects.select_for_update().filter(company=user.company, pk=course_id).first()
    if course is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)

    if course.status not in transition.from_statuses:
        raise DomainError(
            'COURSE_INVALID_STATE',
            f'Action "{action}" is not allowed for a course in status {course.status}.',
            details={'current_state': course.status, 'action': action,
                     'allowed_from': sorted(transition.from_statuses)},
        )
    reason = (reason or '').strip()
    if transition.requires_reason and not reason:
        raise DomainError('COURSE_REASON_REQUIRED', 'A reason is required.', http_status=422)

    before = {'status': course.status}
    Course.objects.filter(pk=course.pk).update(
        status=transition.to_status,
        updated_at=timezone.now(),
        updated_by=user,
        lock_version=F('lock_version') + 1,
    )
    course.refresh_from_db()
    record_audit(
        actor=user,
        action=transition.audit_action,
        resource=course,
        before=before,
        after={'status': course.status},
        metadata={'reason': reason} if reason else None,
    )
    return course
