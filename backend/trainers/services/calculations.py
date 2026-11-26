"""The trainer's fee calculation (UC-B7, ADR-0002, ADR-0003; B-CMD-11/12).

calculate (CALCULATION_RUN): a DRAFT with a snapshot of the revenue received now (gross) and the net
amount from the ACTIVE legal rules; a new draft voids the previous one. approve (CALCULATION_APPROVE):
locks it and the assignment becomes CALCULATED. Payments received after approval don't change it.
"""
import datetime
from decimal import Decimal
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit, snapshot
from core.models import User
from legal.models import LegalRuleSet
from legal.selectors.rule_sets import rule_set_ref_for
from shared.domain.dates import business_today
from shared.domain.errors import DomainError
from trainers.domain.choices import AssignmentStatus, CalculationStatus, DeclarationStatus
from trainers.domain.declaration_rules import service_months
from trainers.domain.fee_rules import ROUNDING, override_errors
from trainers.domain.net_fee import NetFeeBlocked, net_fee_calculate
from trainers.domain.net_fee_breakdown import net_fee_snapshot
from trainers.models import FeeCalculation
from trainers.selectors.calculations import DEFAULT_PAYMENT_DAYS, fee_preview
from trainers.selectors.net_fee_inputs import net_fee_input
from trainers.services.assignments import assignment_lock_for_action, assignment_status_change

CALCULATION_AUDIT_FIELDS = ['version_no', 'status', 'revenue_received', 'fee_percent', 'share_percent',
                            'suggested_gross', 'gross_amount', 'net_amount', 'withheld_tax',
                            'employee_contributions', 'employer_contributions', 'currency']


@transaction.atomic
def calculation_create(
    *,
    user: User,
    assignment_id: UUID,
    gross_override: Decimal | None = None,
    override_reason: str | None = None,
    planned_payment_date: datetime.date | None = None,
    month_amounts: list[dict] | None = None,
    allocation_reason: str | None = None,
) -> FeeCalculation:
    """A DRAFT: gross from the revenue received now (an override needs a reason), net from the legal rules.

    month_amounts: [{month, amount}] for every service month, instead of the whole fee in the last month;
    needs a reason.
    """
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

    payment_date = planned_payment_date or business_today() + datetime.timedelta(days=DEFAULT_PAYMENT_DAYS)
    amounts = _month_amounts(assignment=assignment, month_amounts=month_amounts, reason=allocation_reason)
    try:
        net = net_fee_calculate(net_fee_input(assignment=assignment, declaration=declaration, gross=gross,
                                              payment_date=payment_date, month_amounts=amounts))
    except NetFeeBlocked as blocked:
        raise DomainError(blocked.codes[0], 'The net amount cannot be calculated yet.',
                          details={'blockers': blocked.codes}, http_status=422) from blocked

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
        planned_payment_date=payment_date,
        allocation_policy=net.allocation,
        allocation_reason=(allocation_reason or '').strip() or None,
        recognized_expenses=net.recognized_expenses,
        insurable_base=net.insurable_base,
        employee_contributions=net.employee_contributions,
        employer_contributions=net.employer_contributions,
        tax_base=net.tax_base,
        withheld_tax=net.withheld_tax,
        net_amount=net.net_amount,
        employer_total_cost=net.employer_total_cost,
        tax_rule_set=LegalRuleSet.objects.get(pk=net.tax_rules.id),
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
            'net': net_fee_snapshot(net),
        },
        calculated_by=user,
    )
    calculation.full_clean()
    calculation.save()
    record_audit(actor=user, action='CALCULATION_CREATED', resource=calculation, company=user.company,
                 after=snapshot(calculation, CALCULATION_AUDIT_FIELDS),
                 metadata={'assignment': assignment.code, 'overridden': overridden,
                           'override_reason': calculation.override_reason,
                           'allocation_policy': net.allocation,
                           'rule_sets': sorted({m['rule']['code'] for m in calculation.details_snapshot['net']['months']}),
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
    if _rules_changed(calculation):
        stale.append('legal_rules')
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


def _month_amounts(*, assignment, month_amounts: list[dict] | None, reason: str | None) -> list[Decimal] | None:
    """The accountant's split in service-month order, or None for the whole fee in the last month."""
    if month_amounts is None:
        return None
    if not (reason or '').strip():
        raise DomainError('ALLOCATION_REASON_REQUIRED', 'Changing the month amounts needs a reason.',
                          details={'field': 'allocation_reason'}, http_status=422)
    months = service_months(assignment.service_start_date, assignment.service_end_date)
    given = {row['month'].replace(day=1): row['amount'] for row in month_amounts}
    if set(given) != set(months) or len(given) != len(month_amounts):
        raise DomainError('ALLOCATION_MONTHS_MISMATCH', 'Give one amount for every service month.',
                          details={'field': 'month_amounts', 'months': [m.isoformat() for m in months]},
                          http_status=422)
    return [given[m] for m in months]


def _rules_changed(calculation: FeeCalculation) -> bool:
    """True when the ACTIVE rule set of a pinned month or of the payment date is no longer the pinned one."""
    net = calculation.details_snapshot.get('net')
    if net is None:
        return True  # a gross-only draft from before the net calculation existed
    pins = [(datetime.date.fromisoformat(m['month']), m['rule']) for m in net['months']]
    pins.append((datetime.date.fromisoformat(net['payment_date']), net['tax_rule']))
    for day, pinned in pins:
        current = rule_set_ref_for(day=day)
        if current is None or (current.id, current.checksum) != (pinned['id'], pinned['checksum']):
            return True
    return False
