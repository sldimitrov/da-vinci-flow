"""Acceptance of the completed work (UC-B6, spec 03 §10, protocol 03).

start: a DRAFT acceptance on a COMPLETED assignment. finalize: the result is recorded and locked;
accepted → assignment ACCEPTED, rejected → it stays COMPLETED and a new version can be started.
"""
import datetime
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit, snapshot
from core.models import User
from shared.domain.dates import business_today
from shared.domain.errors import DomainError
from trainers.domain.choices import AcceptanceStatus, AssignmentStatus
from trainers.models import Acceptance
from trainers.services.assignments import assignment_lock_for_action, assignment_status_change

ACCEPTANCE_AUDIT_FIELDS = ['version_no', 'status', 'acceptance_date']
RESULTS = [AcceptanceStatus.ACCEPTED, AcceptanceStatus.ACCEPTED_WITH_REMARKS, AcceptanceStatus.REJECTED]


@transaction.atomic
def acceptance_start(*, user: User, assignment_id: UUID) -> Acceptance:
    """A new DRAFT acceptance (version 1, or the next one after a rejection)."""
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='start_acceptance')
    latest = assignment.acceptances.order_by('-version_no').first()
    if latest is not None and latest.status == AcceptanceStatus.DRAFT:
        raise DomainError('ACCEPTANCE_DRAFT_EXISTS', 'There is already an acceptance in progress.',
                          details={'acceptance_id': str(latest.id)})
    acceptance = Acceptance.objects.create(
        assignment=assignment,
        version_no=(latest.version_no + 1) if latest else 1,
        # A new version after a rejection starts from what was delivered before.
        delivered_volume=latest.delivered_volume if latest else None,
        activities=latest.activities if latest else None,
        created_by=user,
    )
    record_audit(actor=user, action='ACCEPTANCE_CREATED', resource=acceptance, company=user.company,
                 after=snapshot(acceptance, ACCEPTANCE_AUDIT_FIELDS), metadata={'assignment': assignment.code})
    return acceptance


@transaction.atomic
def acceptance_finalize(
    *,
    user: User,
    acceptance_id: UUID,
    result: str,
    acceptance_date: datetime.date,
    delivered_volume: str | None = None,
    activities: str | None = None,
    remarks: str | None = None,
) -> Acceptance:
    """Record the result and lock the acceptance (B-CMD-10)."""
    found = Acceptance.objects.filter(assignment__company=user.company, pk=acceptance_id).first()
    if found is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    assignment = assignment_lock_for_action(user=user, assignment_id=found.assignment_id,
                                            action='finalize_acceptance')
    acceptance = Acceptance.objects.select_for_update().get(pk=found.pk)
    if acceptance.status != AcceptanceStatus.DRAFT:
        raise DomainError('ACCEPTANCE_LOCKED', 'A finalized acceptance cannot be changed.',
                          details={'status': acceptance.status})
    if result not in RESULTS:
        raise DomainError('INVALID_RESULT', 'Unknown acceptance result.', details={'field': 'result'},
                          http_status=422)
    if acceptance_date > business_today():
        raise DomainError('ACCEPTANCE_DATE_IN_FUTURE', 'The acceptance date cannot be in the future.',
                          details={'field': 'acceptance_date'}, http_status=422)
    if acceptance_date < assignment.service_start_date:
        raise DomainError('ACCEPTANCE_BEFORE_SERVICE', 'The acceptance date cannot be before the service started.',
                          details={'field': 'acceptance_date'}, http_status=422)
    remarks = _clean(remarks)
    if result != AcceptanceStatus.ACCEPTED and remarks is None:
        # Remarks, or the corrections needed after a rejection, are what the protocol records.
        raise DomainError('REMARKS_REQUIRED', 'Describe the remarks or the corrections needed.',
                          details={'field': 'remarks'}, http_status=422)

    acceptance.status = result
    acceptance.acceptance_date = acceptance_date
    acceptance.delivered_volume = _clean(delivered_volume)
    acceptance.activities = _clean(activities)
    acceptance.remarks = remarks
    acceptance.accepted_by = user
    acceptance.locked_at = timezone.now()
    acceptance.save(update_fields=['status', 'acceptance_date', 'delivered_volume', 'activities', 'remarks',
                                   'accepted_by', 'locked_at'])
    # Field names and the result only: free-text remarks may name people.
    record_audit(actor=user, action='ACCEPTANCE_FINALIZED', resource=acceptance, company=user.company,
                 before={'status': AcceptanceStatus.DRAFT}, after=snapshot(acceptance, ACCEPTANCE_AUDIT_FIELDS),
                 metadata={'assignment': assignment.code})
    if result != AcceptanceStatus.REJECTED:
        assignment_status_change(assignment, user=user, to_status=AssignmentStatus.ACCEPTED)
    return acceptance


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None
