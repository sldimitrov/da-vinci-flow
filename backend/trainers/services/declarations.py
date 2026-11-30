"""Insurance declaration commands (spec 03 §8, B-CMD-06; form docs/documents/02_...).

A declaration has one row per service month. A draft can be saved half filled;
confirming needs every required answer and locks it. A change after that is a
new version, pre-filled from the confirmed one, which is superseded on confirm.

Audit events hold field names only: the answers (pension, reduced work
capacity, other income) are personal data (spec 09).
"""
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit
from core.models import User
from shared.domain.dates import business_today
from shared.domain.errors import DomainError
from shared.services.model_update import model_update
from trainers.domain.choices import DeclarationStatus
from trainers.domain.declaration_rules import OPEN_STATUSES, service_months
from trainers.models import InsuranceDeclaration, InsuranceMonthStatus, TrainerAssignment
from trainers.selectors.declarations import declaration_blockers

DECLARATION_FIELDS = [
    'declared_at', 'declared_place', 'self_insured', 'self_insured_basis', 'self_insured_from', 'pensioner',
    'pension_granted_on', 'pensioner_insurance_opt_in', 'q4_withholding_requested', 'reduced_work_capacity',
]
# Questions the team dropped from the screen on 2026-10-29: always "Не" (pension, reduced work capacity).
NOT_ASKED_FIELDS = ['pensioner', 'reduced_work_capacity']
MONTH_FIELDS = [
    'insured_on_other_ground', 'other_ground_basis', 'other_income_known', 'other_insurable_income',
    'max_income_declared_reached', 'notes',
]


@transaction.atomic
def declaration_create(*, user: User, assignment_id: UUID) -> InsuranceDeclaration:
    """A new DRAFT: version 1 with empty months, or the next version pre-filled from the confirmed one."""
    assignment = _lock_assignment(user=user, assignment_id=assignment_id)
    latest = assignment.declarations.order_by('-version_no').first()
    if latest is not None and latest.status == DeclarationStatus.DRAFT:
        raise DomainError('DECLARATION_DRAFT_EXISTS', 'There is already a draft declaration.',
                          details={'declaration_id': str(latest.id)})

    previous = latest if latest is not None and latest.status == DeclarationStatus.CONFIRMED else None
    answers = {field: getattr(previous, field) for field in DECLARATION_FIELDS} if previous else {}
    # Not asked on screen since 2026-10-29: stored as "Не" (printed "☒ Не" on form 02).
    for field in NOT_ASKED_FIELDS:
        if answers.get(field) is None:
            answers[field] = False
    declaration = InsuranceDeclaration.objects.create(
        assignment=assignment,
        version_no=(latest.version_no + 1) if latest else 1,
        created_by=user,
        **answers,
    )
    previous_months = {m.period_month: m for m in previous.months.all()} if previous else {}
    InsuranceMonthStatus.objects.bulk_create([
        InsuranceMonthStatus(
            declaration=declaration, period_month=month,
            **({field: getattr(previous_months[month], field) for field in MONTH_FIELDS}
               if month in previous_months else {}),
        )
        for month in service_months(assignment.service_start_date, assignment.service_end_date)
    ])
    record_audit(actor=user, action='DECLARATION_CREATED', resource=declaration, company=user.company,
                 after={'version_no': declaration.version_no, 'status': declaration.status},
                 metadata={'assignment': assignment.code,
                           'copied_from_version': previous.version_no if previous else None})
    return declaration


@transaction.atomic
def declaration_update(*, user: User, declaration_id: UUID, data: dict,
                       months: list[dict] | None = None) -> InsuranceDeclaration:
    """Save answers on a DRAFT. `months` rows are matched by period_month; only the given fields change."""
    declaration = _lock_draft(user=user, declaration_id=declaration_id)
    if data.get('declared_at') and data['declared_at'] > business_today():
        raise DomainError('DECLARED_IN_FUTURE', 'The declaration date cannot be in the future.',
                          details={'field': 'declared_at'}, http_status=422)

    declaration, changed = model_update(instance=declaration, fields=DECLARATION_FIELDS, data=data,
                                        extra={'updated_by': user})
    by_month = {m.period_month: m for m in declaration.months.all()}
    changed_months = []
    for row in months or []:
        month = by_month.get(row['period_month'])
        if month is None:
            raise DomainError('UNKNOWN_MONTH', 'This month is not part of the service period.',
                              details={'period_month': row['period_month'].isoformat()}, http_status=422)
        values = _month_values(row)
        _, month_changed = model_update(instance=month, fields=MONTH_FIELDS, data=values)
        if month_changed:
            changed_months.append(month.period_month.isoformat())

    if changed or changed_months:
        if not changed:  # only months changed: still record who and when
            InsuranceDeclaration.objects.filter(pk=declaration.pk).update(updated_at=timezone.now(), updated_by=user)
        record_audit(actor=user, action='DECLARATION_UPDATED', resource=declaration, company=user.company,
                     metadata={'changed_fields': changed, 'changed_months': changed_months,
                               'version_no': declaration.version_no})
    return declaration


@transaction.atomic
def declaration_confirm(*, user: User, declaration_id: UUID) -> InsuranceDeclaration:
    """Lock a complete DRAFT; the previously confirmed version becomes SUPERSEDED (B-CMD-06)."""
    declaration = _lock_draft(user=user, declaration_id=declaration_id)
    blockers = declaration_blockers(declaration=declaration)
    if blockers:
        raise DomainError('DECLARATION_INCOMPLETE', 'Some answers are still missing.', details={
            'blockers': [{'code': b.code, 'month': b.month.isoformat() if b.month else None} for b in blockers],
        }, http_status=422)

    superseded = declaration.assignment.declarations.filter(status=DeclarationStatus.CONFIRMED).first()
    if superseded is not None:
        superseded.status = DeclarationStatus.SUPERSEDED
        superseded.save(update_fields=['status'])
    # Spec 07 §6.5 keeps these facts per month: copy the declaration-level answers into every row.
    declaration.months.update(self_insured=declaration.self_insured, pensioner=declaration.pensioner,
                              pensioner_insurance_opt_in=declaration.pensioner_insurance_opt_in)
    declaration.status = DeclarationStatus.CONFIRMED
    declaration.locked_at = timezone.now()
    declaration.save(update_fields=['status', 'locked_at'])
    record_audit(actor=user, action='DECLARATION_CONFIRMED', resource=declaration, company=user.company,
                 before={'status': DeclarationStatus.DRAFT}, after={'status': DeclarationStatus.CONFIRMED},
                 metadata={'version_no': declaration.version_no, 'assignment': declaration.assignment.code,
                           'superseded_version': superseded.version_no if superseded else None})
    return declaration


# ---------------------------------------------------------------- helpers

def _lock_assignment(*, user: User, assignment_id: UUID) -> TrainerAssignment:
    assignment = (TrainerAssignment.objects.select_for_update()
                  .filter(company=user.company, pk=assignment_id).first())
    if assignment is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    if assignment.status not in OPEN_STATUSES:
        raise DomainError('INVALID_STATE', 'The declaration can only be filled until the fee is approved.',
                          details={'current_state': assignment.status, 'allowed_from': sorted(OPEN_STATUSES)})
    return assignment


def _lock_draft(*, user: User, declaration_id: UUID) -> InsuranceDeclaration:
    found = InsuranceDeclaration.objects.filter(assignment__company=user.company, pk=declaration_id).first()
    if found is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    _lock_assignment(user=user, assignment_id=found.assignment_id)
    declaration = (InsuranceDeclaration.objects.select_for_update(of=('self',)).select_related('assignment')
                   .prefetch_related('months').get(pk=found.pk))
    if declaration.status != DeclarationStatus.DRAFT:
        raise DomainError('DECLARATION_LOCKED', 'A confirmed declaration cannot be changed; create a new version.',
                          details={'status': declaration.status})
    return declaration


def _month_values(row: dict) -> dict:
    """Normalise one month's answers so a "no" never keeps stale details."""
    values = {field: row[field] for field in MONTH_FIELDS if field in row}
    if values.get('insured_on_other_ground') is False:
        values.update(other_ground_basis=None, other_income_known=None, other_insurable_income=None,
                      max_income_declared_reached=None)
    if values.get('other_income_known') is False:
        values['other_insurable_income'] = None
    if values.get('other_insurable_income') is not None:
        values['other_income_known'] = True
    return values
