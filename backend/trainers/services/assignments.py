"""TrainerAssignment commands (spec 03 §6, B-CMD-03…09, and cancellation §7.3).

Each command locks the assignment row, checks the state machine in
trainers.domain.assignment_flow, and writes the change and its audit event in
one transaction.
"""
import datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit, snapshot
from core.models import User
from core.services.codes import next_code
from courses.domain.status_flow import CourseStatus
from courses.selectors.courses import get_course
from shared.domain.dates import business_today
from shared.domain.errors import DomainError
from shared.services.model_update import model_update
from trainers.domain.assignment_flow import LIVE_STATUSES, TRANSITIONS, action_blockers, period_errors
from trainers.domain.choices import AssignmentStatus, ContractStatus, TrainerStatus
from trainers.models import TrainerAssignment, TrainerContract
from trainers.selectors.assignments import assignment_contract_current, assignment_facts
from trainers.selectors.trainers import trainer_get, trainer_missing_identity

ASSIGNMENT_AUDIT_FIELDS = ['code', 'status', 'service_start_date', 'service_end_date']
CONTRACT_AUDIT_FIELDS = ['contract_number', 'version_no', 'status', 'gross_fee', 'currency', 'payment_due_days']
# A course in these statuses can't get new assignments (spec 03 §3.2, CreateAssignment).
CLOSED_COURSE_STATUSES = {CourseStatus.CANCELLED, CourseStatus.ARCHIVED}


@transaction.atomic
def assignment_create(
    *,
    user: User,
    trainer_id: UUID,
    course_id: UUID,
    service_start_date: datetime.date | None = None,
    service_end_date: datetime.date | None = None,
    assignment_label: str | None = None,
    notes: str | None = None,
) -> TrainerAssignment:
    """A DRAFT assignment. The service period defaults to the course dates."""
    trainer = trainer_get(user=user, trainer_id=trainer_id)
    course = get_course(user, course_id)
    if trainer is None or course is None:
        raise DomainError('NOT_FOUND', 'Trainer or course not found.',
                          details={'trainer_found': trainer is not None, 'course_found': course is not None},
                          http_status=404)
    if trainer.status != TrainerStatus.ACTIVE:
        raise DomainError('TRAINER_NOT_ACTIVE', 'Only an active trainer can get a new assignment.',
                          details={'trainer_status': trainer.status})
    if course.status in CLOSED_COURSE_STATUSES:
        raise DomainError('COURSE_NOT_ASSIGNABLE', 'A cancelled or archived course cannot get trainers.',
                          details={'course_status': course.status})

    start = service_start_date or course.start_date
    end = service_end_date or course.end_date
    errors = period_errors(course_start=course.start_date, course_end=course.end_date, start=start, end=end)
    if errors:
        raise DomainError(errors[0], 'The service period must be a valid range within the course dates.',
                          details={'course_start_date': course.start_date.isoformat(),
                                   'course_end_date': course.end_date.isoformat()},
                          http_status=422)

    # Locks a live assignment of the same pair; the partial unique constraint is the backstop.
    live = TrainerAssignment.objects.select_for_update().filter(
        trainer=trainer, course=course, status__in=LIVE_STATUSES).first()
    if live is not None:
        raise DomainError('DUPLICATE_ACTIVE_ASSIGNMENT', 'This trainer is already assigned to this course.',
                          details={'assignment_id': str(live.id), 'code': live.code})

    assignment = TrainerAssignment.objects.create(
        company=user.company,
        code=next_code(user.company, 'TAS'),
        trainer=trainer,
        course=course,
        assignment_label=_clean(assignment_label),
        service_start_date=start,
        service_end_date=end,
        notes=_clean(notes),
        created_by=user,
    )
    record_audit(actor=user, action='ASSIGNMENT_CREATED', resource=assignment,
                 after={**snapshot(assignment, ASSIGNMENT_AUDIT_FIELDS),
                        'trainer': trainer.code, 'course': course.code})
    return assignment


@transaction.atomic
def assignment_contract_prepare(
    *, user: User, assignment_id: UUID, gross_fee: Decimal, payment_due_days: int,
) -> TrainerContract:
    """Create the draft contract (version 1), or change it until it is signed. → CONTRACT_READY."""
    assignment = _lock_for(user=user, assignment_id=assignment_id, action='prepare_contract')
    missing = trainer_missing_identity(trainer=assignment.trainer)
    if missing:
        # The contract (form 01) needs the trainer's personal number and IBAN (spec 03 §5.1).
        raise DomainError('CONTRACT_INPUT_INCOMPLETE', "Fill in the trainer's personal number and IBAN first.",
                          details={'missing': missing, 'trainer_id': str(assignment.trainer_id)}, http_status=422)
    contract = assignment.contracts.filter(status=ContractStatus.DRAFT).first()
    terms = _terms_snapshot(assignment, gross_fee=gross_fee, payment_due_days=payment_due_days)

    if contract is None:
        contract = TrainerContract(
            assignment=assignment,
            contract_number=f'{assignment.code}/1',
            version_no=1,
            gross_fee=gross_fee,
            currency=assignment.course.currency,
            effective_from=assignment.service_start_date,
            effective_to=assignment.service_end_date,
            payment_due_days=payment_due_days,
            terms_snapshot=terms,
            created_by=user,
        )
        contract.full_clean()
        contract.save()
        record_audit(actor=user, action='CONTRACT_DRAFTED', resource=contract, company=user.company,
                     after=snapshot(contract, CONTRACT_AUDIT_FIELDS), metadata={'assignment': assignment.code})
    else:
        before = snapshot(contract, CONTRACT_AUDIT_FIELDS)
        contract, changed = model_update(
            instance=contract, fields=['gross_fee', 'payment_due_days', 'terms_snapshot'],
            data={'gross_fee': gross_fee, 'payment_due_days': payment_due_days, 'terms_snapshot': terms},
        )
        if changed:
            record_audit(actor=user, action='CONTRACT_DRAFT_UPDATED', resource=contract, company=user.company,
                         before=before, after=snapshot(contract, CONTRACT_AUDIT_FIELDS),
                         metadata={'assignment': assignment.code})

    _move(assignment, user=user, to_status=AssignmentStatus.CONTRACT_READY)
    return contract


@transaction.atomic
def contract_sign(*, user: User, contract_id: UUID, signed_on: datetime.date | None = None) -> TrainerContract:
    """Record that the draft contract was signed: it is locked and the assignment becomes CONTRACTED."""
    found = TrainerContract.objects.filter(assignment__company=user.company, pk=contract_id).first()
    if found is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    assignment = _lock_for(user=user, assignment_id=found.assignment_id, action='sign_contract')
    contract = TrainerContract.objects.select_for_update().get(pk=found.pk)
    if contract.status != ContractStatus.DRAFT:
        raise DomainError('CONTRACT_VERSION_CONFLICT', 'Only a draft contract can be signed.',
                          details={'contract_status': contract.status})
    today = business_today()
    signed_on = signed_on or today
    if signed_on > today:
        raise DomainError('SIGNED_IN_FUTURE', 'The signing date cannot be in the future.',
                          details={'field': 'signed_on'}, http_status=422)

    contract.status = ContractStatus.SIGNED
    contract.signed_at = datetime.datetime.combine(signed_on, datetime.time.min,
                                                   tzinfo=ZoneInfo(settings.BUSINESS_TIME_ZONE))
    contract.locked_at = timezone.now()
    contract.save(update_fields=['status', 'signed_at', 'locked_at'])
    record_audit(actor=user, action='CONTRACT_SIGNED', resource=contract, company=user.company,
                 before={'status': ContractStatus.DRAFT},
                 after={**snapshot(contract, CONTRACT_AUDIT_FIELDS), 'signed_on': signed_on.isoformat()},
                 metadata={'assignment': assignment.code})
    _move(assignment, user=user, to_status=AssignmentStatus.CONTRACTED)
    return contract


@transaction.atomic
def assignment_activate(*, user: User, assignment_id: UUID) -> TrainerAssignment:
    """CONTRACTED → ACTIVE once the service period has started (B-CMD-08)."""
    assignment = _lock_for(user=user, assignment_id=assignment_id, action='activate')
    _move(assignment, user=user, to_status=AssignmentStatus.ACTIVE)
    return assignment


@transaction.atomic
def assignment_complete(*, user: User, assignment_id: UUID) -> TrainerAssignment:
    """ACTIVE → COMPLETED: an admin confirms the work is done (B-CMD-09; no automatic acceptance)."""
    assignment = _lock_for(user=user, assignment_id=assignment_id, action='complete')
    _move(assignment, user=user, to_status=AssignmentStatus.COMPLETED, completed_at=timezone.now())
    return assignment


@transaction.atomic
def assignment_cancel(*, user: User, assignment_id: UUID, reason: str) -> TrainerAssignment:
    """Cancel before the service starts (spec 03 §7.3). A draft contract is cancelled, a signed one terminated."""
    reason = (reason or '').strip()
    if not reason:
        raise DomainError('REASON_REQUIRED', 'A reason is required.', details={'field': 'reason'}, http_status=422)
    assignment = _lock_for(user=user, assignment_id=assignment_id, action='cancel')

    contract = assignment_contract_current(assignment=assignment)
    if contract is not None and contract.status in (ContractStatus.DRAFT, ContractStatus.SIGNED):
        before = contract.status
        contract.status = ContractStatus.CANCELLED if before == ContractStatus.DRAFT else ContractStatus.TERMINATED
        contract.save(update_fields=['status'])
        record_audit(actor=user, action=f'CONTRACT_{contract.status}', resource=contract, company=user.company,
                     before={'status': before}, after={'status': contract.status},
                     metadata={'assignment': assignment.code, 'reason': reason})
    _move(assignment, user=user, to_status=AssignmentStatus.CANCELLED, reason=reason)
    return assignment


# ---------------------------------------------------------------- helpers

def _lock_for(*, user: User, assignment_id: UUID, action: str) -> TrainerAssignment:
    """Lock the assignment and check that `action` is allowed now (status and rule blockers)."""
    assignment = (TrainerAssignment.objects.select_for_update(of=('self',))
                  .filter(company=user.company, pk=assignment_id).select_related('trainer', 'course').first())
    if assignment is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    transition = TRANSITIONS[action]
    if assignment.status not in transition.from_statuses:
        raise DomainError('INVALID_STATE', f'Action "{action}" is not allowed in status {assignment.status}.',
                          details={'current_state': assignment.status, 'action': action,
                                   'allowed_from': sorted(transition.from_statuses)})
    blockers = action_blockers(action, assignment_facts(assignment=assignment))
    if blockers:
        raise DomainError(blockers[0], f'Action "{action}" is blocked.',
                          details={'blockers': blockers, 'action': action,
                                   'service_start_date': assignment.service_start_date.isoformat()})
    return assignment


def _move(assignment: TrainerAssignment, *, user: User, to_status: str, reason: str | None = None,
          **fields) -> None:
    """Save a status change (plus any extra fields) and audit it; a re-entry into the same status isn't audited."""
    before = assignment.status
    for name, value in fields.items():
        setattr(assignment, name, value)
    assignment.status = to_status
    assignment.updated_at = timezone.now()
    assignment.updated_by = user
    assignment.lock_version += 1
    assignment.save(update_fields=['status', 'updated_at', 'updated_by', 'lock_version', *fields])
    if before != to_status:
        record_audit(actor=user, action=f'ASSIGNMENT_{to_status}', resource=assignment,
                     before={'status': before}, after={'status': to_status},
                     metadata={'reason': reason} if reason else None)


def _terms_snapshot(assignment: TrainerAssignment, *, gross_fee: Decimal, payment_due_days: int) -> dict:
    """The contract terms as agreed (spec 07 §6.3, terms_snapshot); later the input for documents."""
    return {
        'trainer': {'code': assignment.trainer.code, 'full_name': assignment.trainer.full_name,
                    'address': assignment.trainer.address},
        'course': {'code': assignment.course.code, 'name': assignment.course.name},
        'gross_fee': str(gross_fee),
        'currency': assignment.course.currency,
        'effective_from': assignment.service_start_date.isoformat(),
        'effective_to': assignment.service_end_date.isoformat(),
        'payment_event': 'AFTER_ACCEPTANCE',
        'payment_due_days': payment_due_days,
    }


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    return value.strip() or None
