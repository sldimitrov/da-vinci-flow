"""The approved calculations a D1 / D6 export covers (UC-B9, decided 2026-11-05).

A calculation belongs to the month of its planned payment date (no actual payments yet, UC-B8).
Calculations from before the net part (gross only) have no month breakdown and are left out.
Reads the full personal number (spec 09: RESTRICTED); the export view audits every download.
"""
import datetime
from dataclasses import dataclass

from core.models import User
from documents.services.nap_forms import nap_d1_render, nap_d6_render
from trainers.domain.choices import CalculationStatus, ContractStatus
from trainers.domain.compliance_reports import (
    PreviewRow,
    ReportSource,
    d1_forms,
    d6_columns,
    preview_rows,
    source_table,
)
from trainers.models import FeeCalculation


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


def compliance_report_sources(*, user: User, month: datetime.date) -> list[ReportSource]:
    """Every approved calculation of the company with a planned payment in `month` (any day of it)."""
    calculations = (
        FeeCalculation.objects
        .filter(assignment__company=user.company, status=CalculationStatus.APPROVED,
                planned_payment_date__year=month.year, planned_payment_date__month=month.month)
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
            payment_date=calculation.planned_payment_date,
            net_snapshot=net,
        ))
    return sources
