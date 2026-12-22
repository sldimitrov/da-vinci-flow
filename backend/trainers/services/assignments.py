"""TrainerAssignment commands (spec 03 §6, B-CMD-03…09, cancellation §7.3) in the ADR-0002 order.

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
from courses.models import Course
from courses.selectors.courses import get_course
from shared.domain.dates import business_today
from shared.domain.errors import DomainError
from shared.services.model_update import model_update
from trainers.domain.assignment_flow import LIVE_STATUSES, TRANSITIONS, action_blockers, period_errors
from trainers.domain.choices import AssignmentStatus, ContractStatus, TrainerStatus
from trainers.models import InsuranceDeclaration, TrainerAssignment, TrainerContract
from trainers.selectors.assignments import assignment_facts
from trainers.selectors.calculations import calculation_approved
from trainers.selectors.trainers import trainer_get, trainer_missing_identity

ASSIGNMENT_AUDIT_FIELDS = ['code', 'status', 'service_start_date', 'service_end_date', 'fee_share_percent']
CONTRACT_AUDIT_FIELDS = ['contract_number', 'version_no', 'status', 'gross_fee', 'currency', 'payment_due_days']
# A course in these statuses can't get new assignments (spec 03 §3.2, CreateAssignment).
CLOSED_COURSE_STATUSES = {CourseStatus.CANCELLED, CourseStatus.ARCHIVED}
FULL_SHARE = Decimal('100')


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
    fee_share_percent: Decimal = FULL_SHARE,
) -> TrainerAssignment:
    """A DRAFT assignment. The service period defaults to the course dates, the fee share to 100%."""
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
        fee_share_percent=fee_share_percent,
        notes=_clean(notes),
        created_by=user,
    )
    record_audit(actor=user, action='ASSIGNMENT_CREATED', resource=assignment,
                 after={**snapshot(assignment, ASSIGNMENT_AUDIT_FIELDS),
                        'trainer': trainer.code, 'course': course.code})
    return assignment


@transaction.atomic
def assignment_fee_share_update(*, user: User, assignment_id: UUID, fee_share_percent: Decimal) -> TrainerAssignment:
    """Change the trainer's share of the trainers' part (several trainers on one course, ADR-0002).

    Only until the fee is approved; the shares on the course must add up to 100% before calculating.
    """
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='update_fee_share')
    before = snapshot(assignment, ['fee_share_percent'])
    assignment, changed = model_update(
        instance=assignment, fields=['fee_share_percent'], data={'fee_share_percent': fee_share_percent},
        extra={'updated_at': timezone.now(), 'updated_by': user, 'lock_version': assignment.lock_version + 1},
    )
    if changed:
        record_audit(actor=user, action='ASSIGNMENT_FEE_SHARE_UPDATED', resource=assignment,
                     before=before, after=snapshot(assignment, ['fee_share_percent']))
    return assignment


def assignment_course_dates_conflicts(*, course: Course, old: tuple[datetime.date, datetime.date],
                                      new: tuple[datetime.date, datetime.date]) -> list[str]:
    """Codes of the assignments that would fall outside the course if its dates changed from old to new."""
    movable = _movable_assignment_ids(course)
    live = TrainerAssignment.objects.filter(course=course, status__in=LIVE_STATUSES).order_by('code')
    conflicts = []
    for assignment in live:
        start, end = assignment.service_start_date, assignment.service_end_date
        if assignment.pk in movable:
            start, end = _moved_period(assignment, old, new)
        if period_errors(course_start=new[0], course_end=new[1], start=start, end=end):
            conflicts.append(assignment.code)
    return conflicts


@transaction.atomic
def assignments_follow_course_dates(*, user: User, course: Course, old: tuple[datetime.date, datetime.date],
                                    new: tuple[datetime.date, datetime.date]) -> list[TrainerAssignment]:
    """Move the assignments that start or end with the course to its new dates.

    Only DRAFT assignments without a declaration move: from there on the period is part of what was
    declared, accepted and paid. Check `assignment_course_dates_conflicts` first.
    """
    moved = []
    for assignment in TrainerAssignment.objects.select_for_update().filter(pk__in=_movable_assignment_ids(course)):
        start, end = _moved_period(assignment, old, new)
        before = snapshot(assignment, ['service_start_date', 'service_end_date'])
        assignment, changed = model_update(
            instance=assignment, fields=['service_start_date', 'service_end_date'],
            data={'service_start_date': start, 'service_end_date': end},
            extra={'updated_at': timezone.now(), 'updated_by': user, 'lock_version': assignment.lock_version + 1},
        )
        if changed:
            record_audit(actor=user, action='ASSIGNMENT_UPDATED', resource=assignment, before=before,
                         after=snapshot(assignment, ['service_start_date', 'service_end_date']),
                         metadata={'reason': 'course dates changed'})
            moved.append(assignment)
    return moved


def _movable_assignment_ids(course: Course) -> set[UUID]:
    declared = InsuranceDeclaration.objects.filter(assignment__course=course).values('assignment_id')
    return set(TrainerAssignment.objects.filter(course=course, status=AssignmentStatus.DRAFT)
               .exclude(pk__in=declared).values_list('pk', flat=True))


def _moved_period(assignment: TrainerAssignment, old: tuple, new: tuple) -> tuple[datetime.date, datetime.date]:
    start, end = assignment.service_start_date, assignment.service_end_date
    return (new[0] if start == old[0] else start), (new[1] if end == old[1] else end)


@transaction.atomic
def assignment_contract_prepare(*, user: User, assignment_id: UUID, payment_due_days: int) -> TrainerContract:
    """Create the draft contract (version 1) with the approved gross fee, or change it until it is signed.

    CALCULATED → CONTRACT_READY. The fee is not typed in: it comes from the approved calculation.
    """
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='prepare_contract')
    missing = trainer_missing_identity(trainer=assignment.trainer)
    if missing:
        # The contract (form 01) needs the trainer's personal number, IBAN and address (spec 03 §5.1).
        raise DomainError('CONTRACT_INPUT_INCOMPLETE', "Fill in the trainer's personal number, IBAN and address first.",
                          details={'missing': missing, 'trainer_id': str(assignment.trainer_id)}, http_status=422)
    calculation = calculation_approved(assignment=assignment)
    if calculation is None:  # the CALCULATED status guarantees one; this guards inconsistent data
        raise DomainError('CALCULATION_NOT_APPROVED', 'The fee calculation must be approved first.')
    gross_fee = calculation.gross_amount
    contract = assignment.contracts.filter(status=ContractStatus.DRAFT).first()
    terms = _terms_snapshot(assignment, gross_fee=gross_fee, payment_due_days=payment_due_days,
                            calculation_version=calculation.version_no)

    if contract is None:
        contract = TrainerContract(
            assignment=assignment,
            contract_number=f'{assignment.code}/1',
            version_no=1,
            gross_fee=gross_fee,
            fee_calculation=calculation,
            currency=calculation.currency,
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
            instance=contract, fields=['payment_due_days', 'terms_snapshot'],
            data={'payment_due_days': payment_due_days, 'terms_snapshot': terms},
        )
        if 'payment_due_days' in changed:
            record_audit(actor=user, action='CONTRACT_DRAFT_UPDATED', resource=contract, company=user.company,
                         before=before, after=snapshot(contract, CONTRACT_AUDIT_FIELDS),
                         metadata={'assignment': assignment.code})

    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.CONTRACT_READY)
    return contract


@transaction.atomic
def contract_sign(*, user: User, contract_id: UUID, signed_on: datetime.date | None = None) -> TrainerContract:
    """Record that the draft contract was signed: it is locked and the assignment becomes CONTRACTED."""
    found = TrainerContract.objects.filter(assignment__company=user.company, pk=contract_id).first()
    if found is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    assignment = assignment_lock_for_action(user=user, assignment_id=found.assignment_id, action='sign_contract')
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
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.CONTRACTED)
    return contract


@transaction.atomic
def assignment_activate(*, user: User, assignment_id: UUID) -> TrainerAssignment:
    """DRAFT → ACTIVE once the service period has started (B-CMD-08; no contract needed, ADR-0002)."""
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='activate')
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.ACTIVE)
    return assignment


@transaction.atomic
def assignment_complete(*, user: User, assignment_id: UUID) -> TrainerAssignment:
    """ACTIVE → COMPLETED: an admin confirms the work is done (B-CMD-09; no automatic acceptance)."""
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='complete')
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.COMPLETED,
                             completed_at=timezone.now())
    return assignment


@transaction.atomic
def assignment_cancel(*, user: User, assignment_id: UUID, reason: str) -> TrainerAssignment:
    """Cancel before the course runs (DRAFT only, ADR-0002). There is no contract yet at that point."""
    reason = (reason or '').strip()
    if not reason:
        raise DomainError('REASON_REQUIRED', 'A reason is required.', details={'field': 'reason'}, http_status=422)
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='cancel')
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.CANCELLED, reason=reason)
    return assignment


@transaction.atomic
def assignment_mark_paid(*, user: User, assignment_id: UUID, paid_on: datetime.date) -> TrainerAssignment:
    """CONTRACTED → PAID: the net fee was paid outside the system (ADR-0004). paid_on decides the D1/D6 month."""
    if paid_on > business_today():
        raise DomainError('PAID_ON_IN_FUTURE', 'The payment date cannot be in the future.',
                          details={'field': 'paid_on'}, http_status=422)
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='mark_paid')
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.PAID, paid_on=paid_on)
    return assignment


@transaction.atomic
def assignment_payment_undo(*, user: User, assignment_id: UUID, reason: str) -> TrainerAssignment:
    """PAID → CONTRACTED for a payment marked by mistake. The audit trail keeps the original mark."""
    reason = (reason or '').strip()
    if not reason:
        raise DomainError('REASON_REQUIRED', 'A reason is required.', details={'field': 'reason'}, http_status=422)
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='undo_payment')
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.CONTRACTED, reason=reason,
                             paid_on=None)
    return assignment


@transaction.atomic
def assignment_mark_reported(*, user: User, assignment_id: UUID) -> TrainerAssignment:
    """PAID → REPORTED: D1 / D6 filed outside the system (UC-B9)."""
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='mark_reported')
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.REPORTED, reported_at=timezone.now())
    return assignment


# ---------------------------------------------------------------- shared by the Process B commands

def assignment_lock_for_action(*, user: User, assignment_id: UUID, action: str) -> TrainerAssignment:
    """Lock the assignment and check that `action` is allowed now (status and rule blockers)."""
    assignment = (TrainerAssignment.objects.select_for_update(of=('self',))
                  .filter(company=user.company, pk=assignment_id)
                  .select_related('trainer', 'course', 'company').first())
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


def assignment_status_change(assignment: TrainerAssignment, *, user: User, to_status: str,
                             reason: str | None = None, **fields) -> None:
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


def _terms_snapshot(assignment: TrainerAssignment, *, gross_fee: Decimal, payment_due_days: int,
                    calculation_version: int) -> dict:
    """The contract terms as agreed (spec 07 §6.3, terms_snapshot); later the input for documents."""
    return {
        'trainer': {'code': assignment.trainer.code, 'full_name': assignment.trainer.full_name,
                    'address': assignment.trainer.address},
        'course': {'code': assignment.course.code, 'name': assignment.course.name},
        'gross_fee': str(gross_fee),
        'fee_calculation_version': calculation_version,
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
