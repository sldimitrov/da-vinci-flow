"""The approved calculations a D1 / D6 export covers (UC-B9, decided 2026-11-05).

A calculation belongs to the month of its planned payment date (no actual payments yet, UC-B8).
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
    """Who the month's D1 / D6 will include, before downloading. No personal number, so not audited."""
    sources = compliance_report_sources(user=user, month=month)
    return ComplianceExportPreview(rows=preview_rows(sources), d1_form_count=len(d1_forms(sources)),
                                   d6_column_count=len(d6_columns(sources)))


def compliance_export_file(*, user: User, report_type: str, month: datetime.date) -> ComplianceFile:
    """The official D1 or D6 form filled in for the month, plus the „Данни“ sheet of the source rows."""
    company = user.company
    sources = compliance_report_sources(user=user, month=month)
    table = source_table(sources)
    if report_type == 'D1':
        forms = d1_forms(sources)
        return ComplianceFile(nap_d1_render(company_code=company.eik, forms=forms, source=table), len(forms))
    columns = d6_columns(sources)
    content = nap_d6_render(company_code=company.eik, company_name=company.legal_name,
                            email=company.notification_email, columns=columns, source=table)
    return ComplianceFile(content, len(columns))


def compliance_report_calculations(*, user: User, month: datetime.date) -> QuerySet[FeeCalculation]:
    """Every approved calculation of the company whose payment falls in `month` (any day of it): the actual
    payment date once the fee is marked paid (ADR-0004), the planned one until then."""
    paid = Q(assignment__status__in=PAID_STATUSES)
    return (
        FeeCalculation.objects
        .filter(assignment__company=user.company, status=CalculationStatus.APPROVED)
        .filter((paid & Q(assignment__paid_on__year=month.year, assignment__paid_on__month=month.month))
                | (~paid & Q(planned_payment_date__year=month.year, planned_payment_date__month=month.month)))
    )


def compliance_report_assignment_ids(*, user: User, month: datetime.date, statuses: set[str]) -> list[UUID]:
    """The assignments in the month's D1 / D6 (with a net breakdown) that are in one of `statuses`."""
    calculations = compliance_report_calculations(user=user, month=month).filter(assignment__status__in=statuses)
    return [c.assignment_id for c in calculations.order_by('assignment__code') if c.details_snapshot.get('net')]


def compliance_report_sources(*, user: User, month: datetime.date) -> list[ReportSource]:
    """The month's approved calculations as report rows; gross-only calculations (no net part) are left out."""
    calculations = (
        compliance_report_calculations(user=user, month=month)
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
        sources.append(ReportSource(
            assignment_code=assignment.code,
            course_name=assignment.course.name,
            trainer_first_name=trainer.first_name,
            trainer_middle_name=trainer.middle_name,
            trainer_last_name=trainer.last_name,
            personal_id_type=trainer.personal_id_type,
            personal_id=trainer.personal_id,
            contract_signed=any(c.status == ContractStatus.SIGNED for c in assignment.contracts.all()),
            calculation_version=calculation.version_no,
            payment_date=assignment.paid_on if assignment.status in PAID_STATUSES else calculation.planned_payment_date,
            net_snapshot=net,
            assignment_status=assignment.status,
        ))
    return sources
