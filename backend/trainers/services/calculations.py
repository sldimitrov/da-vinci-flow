"""The trainer's fee calculation (UC-B7, ADR-0002; B-CMD-11/12).

calculate (CALCULATION_RUN): a DRAFT with a snapshot of the revenue received now; a new draft voids
the previous one. approve (CALCULATION_APPROVE): locks it and the assignment becomes CALCULATED.
Payments received after approval don't change it.
"""
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit, snapshot
from core.models import User
from shared.domain.errors import DomainError
from trainers.domain.choices import AssignmentStatus, CalculationStatus, DeclarationStatus
from trainers.domain.fee_rules import ROUNDING, override_errors
from trainers.models import FeeCalculation
from trainers.selectors.calculations import fee_preview
from trainers.services.assignments import assignment_lock_for_action, assignment_status_change

CALCULATION_AUDIT_FIELDS = ['version_no', 'status', 'revenue_received', 'fee_percent', 'share_percent',
                            'suggested_gross', 'gross_amount', 'currency']


@transaction.atomic
def calculation_create(
    *, user: User, assignment_id: UUID, gross_override: Decimal | None = None, override_reason: str | None = None,
) -> FeeCalculation:
    """A DRAFT calculation from the revenue received now; an override needs a reason."""
    assignment = assignment_lock_for_action(user=user, assignment_id=assignment_id, action='calculate')
    errors = override_errors(gross_override=gross_override, override_reason=override_reason)
    if errors:
        raise DomainError(errors[0], 'A different amount than suggested needs a reason.',
                          details={'field': 'override_reason' if errors[0] == 'OVERRIDE_REASON_REQUIRED'
                                   else 'gross_override'}, http_status=422)
    declaration = assignment.declarations.filter(status=DeclarationStatus.CONFIRMED).first()

    preview = fee_preview(assignment=assignment)
    suggested = preview.suggested_gross
    overridden = gross_override is not None and gross_override != suggested
    gross = gross_override if overridden else suggested

    previous = assignment.calculations.filter(status=CalculationStatus.DRAFT).first()
    if previous is not None:
        previous.status = CalculationStatus.VOID
        previous.save(update_fields=['status'])
    latest = assignment.calculations.order_by('-version_no').first()
    calculation = FeeCalculation(
        assignment=assignment,
        version_no=(latest.version_no + 1) if latest else 1,
        insurance_declaration=declaration,
        currency=preview.currency,
        revenue_received=preview.revenue_received,
        fee_percent=preview.fee_percent,
        share_percent=preview.share_percent,
        suggested_gross=suggested,
        gross_amount=gross,
        override_reason=override_reason.strip() if overridden else None,
        details_snapshot={
            'formula': 'revenue_received × fee_percent / 100 × share_percent / 100',
            'rounding': ROUNDING,
            'revenue_received': str(preview.revenue_received),
            'fee_percent': str(preview.fee_percent),
            'share_percent': str(preview.share_percent),
            'course_shares_total': str(preview.course_shares_total),
            'suggested_gross': str(suggested),
            'gross_amount': str(gross),
            'overridden': overridden,
            'declaration_version': declaration.version_no,
            'course': assignment.course.code,
            # The net amount needs the versioned legal rule set (#14).
            'net': 'PENDING_LEGAL_RULES',
        },
        calculated_by=user,
    )
    calculation.full_clean()
    calculation.save()
    record_audit(actor=user, action='CALCULATION_CREATED', resource=calculation, company=user.company,
                 after=snapshot(calculation, CALCULATION_AUDIT_FIELDS),
                 metadata={'assignment': assignment.code, 'overridden': overridden,
                           'override_reason': calculation.override_reason,
                           'voided_version': previous.version_no if previous else None})
    return calculation


@transaction.atomic
def calculation_approve(*, user: User, calculation_id: UUID) -> FeeCalculation:
    """Lock the draft; the assignment becomes CALCULATED (accountant only, separation of duties)."""
    found = FeeCalculation.objects.filter(assignment__company=user.company, pk=calculation_id).first()
    if found is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    assignment = assignment_lock_for_action(user=user, assignment_id=found.assignment_id,
                                            action='approve_calculation')
    calculation = FeeCalculation.objects.select_for_update().select_related('insurance_declaration').get(pk=found.pk)
    if calculation.status != CalculationStatus.DRAFT:
        raise DomainError('CALCULATION_VERSION_CONFLICT', 'Only the current draft calculation can be approved.',
                          details={'calculation_status': calculation.status})
    # Inputs that changed after the draft was made: recalculate instead of approving old numbers.
    stale = []
    if calculation.share_percent != assignment.fee_share_percent:
        stale.append('share_percent')
    if calculation.insurance_declaration.status != DeclarationStatus.CONFIRMED:
        stale.append('insurance_declaration')
    if stale:
        raise DomainError('CALCULATION_STALE', 'The inputs changed after this draft was made; calculate again.',
                          details={'changed': stale})

    calculation.status = CalculationStatus.APPROVED
    calculation.approved_at = timezone.now()
    calculation.approved_by = user
    calculation.locked_at = calculation.approved_at
    calculation.save(update_fields=['status', 'approved_at', 'approved_by', 'locked_at'])
    record_audit(actor=user, action='CALCULATION_APPROVED', resource=calculation, company=user.company,
                 before={'status': CalculationStatus.DRAFT}, after=snapshot(calculation, CALCULATION_AUDIT_FIELDS),
                 metadata={'assignment': assignment.code})
    assignment_status_change(assignment, user=user, to_status=AssignmentStatus.CALCULATED)
    return calculation
