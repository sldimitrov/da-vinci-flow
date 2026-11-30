"""The approved calculations a D1 / D6 export covers (UC-B9, decided 2026-11-05, revised 2026-11-17).

The files contain only fees marked paid (ADR-0004), by the month of the actual payment: an approved but
unpaid fee is a forecast, never a filed obligation (accountant's guide, 2026-11-17). The preview also
lists the unpaid fees whose planned payment falls in the month, marked as a forecast.
Calculations from before the net part (gross only) have no month breakdown and are left out.
Reads the full personal number (spec 09: RESTRICTED); the export view audits every download.
"""
import datetime
from dataclasses import dataclass
from uuid import UUID

from django.db.models import Q, QuerySet

from core.models import User
from documents.services.nap_forms import nap_d1_render, nap_d6_render
from trainers.domain.choices import AssignmentStatus, CalculationStatus, ContractStatus
from trainers.domain.compliance_reports import (
    PreviewRow,
    ReportSource,
    d1_forms,
    d6_columns,
    d6_matches_d1_check,
    preview_rows,
    source_table,
)
from trainers.models import FeeCalculation

# Marked paid by hand (ADR-0004): these go by the actual payment date.
PAID_STATUSES = (AssignmentStatus.PAID, AssignmentStatus.REPORTED)


@dataclass(frozen=True)
class ComplianceFile:
    content: bytes
    form_count: int   # D1 forms (person-months) or D6 columns (months)


@dataclass(frozen=True)
class ComplianceExportPreview:
    rows: list[PreviewRow]
    d1_form_count: int
    d6_column_count: int


def compliance_export_preview(*, user: User, month: datetime.date) -> ComplianceExportPreview:
    """Who the month's D1 / D6 will include, before downloading, plus the unpaid fees planned for the month
    (a forecast). The counts are of the files. No personal number, so not audited."""
    sources = compliance_report_sources(user=user, month=month, include_planned=True)
    paid = [s for s in sources if s.paid]
    return ComplianceExportPreview(rows=preview_rows(sources), d1_form_count=len(d1_forms(paid)),
                                   d6_column_count=len(d6_columns(paid, payment_month=month)))


def compliance_export_file(*, user: User, report_type: str, month: datetime.date) -> ComplianceFile:
    """The official D1 or D6 form filled in for the month, plus the „Данни“ sheet of the source rows."""
    company = user.company
    sources = compliance_report_sources(user=user, month=month)
    table = source_table(sources)
    forms = d1_forms(sources)
    columns = d6_columns(sources, payment_month=month)
    d6_matches_d1_check(forms, columns)
    if report_type == 'D1':
        return ComplianceFile(nap_d1_render(company_code=company.eik, forms=forms, source=table), len(forms))
    content = nap_d6_render(company_code=company.eik, company_name=company.legal_name,
                            email=company.notification_email, columns=columns, source=table)
    return ComplianceFile(content, len(columns))


def compliance_report_calculations(*, user: User, month: datetime.date,
                                   include_planned: bool = False) -> QuerySet[FeeCalculation]:
    """Every approved calculation of the company marked paid in `month` (any day of it, ADR-0004). With
    `include_planned`, also the unpaid ones whose planned payment date is in `month` (preview only)."""
    paid = Q(assignment__status__in=PAID_STATUSES)
    in_month = paid & Q(assignment__paid_on__year=month.year, assignment__paid_on__month=month.month)
    if include_planned:
        in_month |= ~paid & Q(planned_payment_date__year=month.year, planned_payment_date__month=month.month)
    return (
        FeeCalculation.objects
        .filter(assignment__company=user.company, status=CalculationStatus.APPROVED)
        .filter(in_month)
    )


def compliance_report_assignment_ids(*, user: User, month: datetime.date, statuses: set[str]) -> list[UUID]:
    """The assignments in the month's D1 / D6 (with a net breakdown) that are in one of `statuses`."""
    calculations = compliance_report_calculations(user=user, month=month).filter(assignment__status__in=statuses)
    return [c.assignment_id for c in calculations.order_by('assignment__code') if c.details_snapshot.get('net')]


def compliance_report_sources(*, user: User, month: datetime.date,
                              include_planned: bool = False) -> list[ReportSource]:
    """The month's approved calculations as report rows; gross-only calculations (no net part) are left out."""
    calculations = (
        compliance_report_calculations(user=user, month=month, include_planned=include_planned)
        .select_related('assignment__trainer', 'assignment__course')
        .prefetch_related('assignment__contracts')
        .order_by('assignment__code')
    )
    sources = []
    for calculation in calculations:
        net = calculation.details_snapshot.get('net')
        if not net:
            continue
        assignment = calculation.assignment
        trainer = assignment.trainer
        paid = assignment.status in PAID_STATUSES
        sources.append(ReportSource(
            trainer_id=str(trainer.id),
            assignment_code=assignment.code,
            course_name=assignment.course.name,
            trainer_first_name=trainer.first_name,
            trainer_middle_name=trainer.middle_name,
            trainer_last_name=trainer.last_name,
            personal_id_type=trainer.personal_id_type,
            personal_id=trainer.personal_id,
            contract_signed=any(c.status == ContractStatus.SIGNED for c in assignment.contracts.all()),
            calculation_version=calculation.version_no,
            payment_date=assignment.paid_on if paid else calculation.planned_payment_date,
            net_snapshot=net,
            assignment_status=assignment.status,
            paid=paid,
        ))
    return sources
