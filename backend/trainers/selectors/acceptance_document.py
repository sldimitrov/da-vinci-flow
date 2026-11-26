"""The data for protocol 03 (docs/documents/03_PROTOKOL_IZVARSHENA_PRIETA_RABOTA_FINAL.docx, spec 10 §8).

The result is printed as the form's checkboxes (☒ chosen, ☐ not); partial acceptance is not in the
MVP, so its box stays empty. The fee rows show the approved gross once the calculation is approved
(ADR-0002 calculates it after the protocol); until then they keep the form's blanks. The contract
row works the same way. Reads the full personal number (spec 09: RESTRICTED); downloads are audited.
"""
from documents.domain.formatting import BLANK_DATE, BLANK_LINE, document_date, document_money
from shared.domain.dates import business_date
from trainers.domain.choices import AcceptanceStatus
from trainers.models import Acceptance
from trainers.selectors.assignments import assignment_contract_current
from trainers.selectors.calculations import calculation_approved

TEMPLATE_NAME = 'acceptance_protocol_v1.docx'
CHECKED, EMPTY = '☒', '☐'
DOTS = '·' * 60
BLANK_AMOUNT = '________________________ EUR'


def acceptance_document_context(*, acceptance: Acceptance) -> dict:
    assignment = acceptance.assignment
    trainer, course, company = assignment.trainer, assignment.course, assignment.company
    contract = assignment_contract_current(assignment=assignment)
    calculation = calculation_approved(assignment=assignment)
    status = acceptance.status
    accepted = status in (AcceptanceStatus.ACCEPTED, AcceptanceStatus.ACCEPTED_WITH_REMARKS)
    gross = f'{document_money(calculation.gross_amount)} {calculation.currency}' if calculation else BLANK_AMOUNT
    remarks = acceptance.remarks or DOTS
    reference = assignment.code + (f' — {assignment.assignment_label}' if assignment.assignment_label else '')
    return {
        'protocol': {
            'number': f'{assignment.code}-П{acceptance.version_no}',
            'date': document_date(acceptance.acceptance_date),
            # The form has separate lines for remarks and for the corrections after a rejection.
            'remarks': remarks if status == AcceptanceStatus.ACCEPTED_WITH_REMARKS else DOTS,
            'corrections': remarks if status == AcceptanceStatus.REJECTED else DOTS,
        },
        'check': {
            'accepted': CHECKED if status == AcceptanceStatus.ACCEPTED else EMPTY,
            'with_remarks': CHECKED if status == AcceptanceStatus.ACCEPTED_WITH_REMARKS else EMPTY,
            'rejected': CHECKED if status == AcceptanceStatus.REJECTED else EMPTY,
            'full': CHECKED if accepted else EMPTY,
        },
        'contract': {
            'number': contract.contract_number if contract else BLANK_LINE,
            'date': document_date(business_date(contract.signed_at)) if contract and contract.signed_at
            else BLANK_DATE,
        },
        'assignment': {'reference': reference},
        'course': {'name': f'{course.name} ({course.code})'},
        'company': {
            'legal_name': company.legal_name, 'eik': company.eik,
            'representative': company.representative_name or BLANK_LINE,
            'representative_title': company.representative_title or BLANK_LINE,
        },
        'trainer': {'full_name': trainer.full_name, 'personal_id': trainer.personal_id or BLANK_LINE},
        'period': {'start': document_date(assignment.service_start_date),
                   'end': document_date(assignment.service_end_date)},
        'acceptance': {
            'delivered_volume': acceptance.delivered_volume
            or '________ учебни часа / ________ сесии / ________ модули / друго: __________',
            'topics': assignment.assignment_label or BLANK_LINE,
            'activities': acceptance.activities or BLANK_LINE,
        },
        'fee': {'gross': gross, 'accepted_gross': gross if accepted else BLANK_AMOUNT},
    }


def acceptance_document_filename(*, acceptance: Acceptance) -> str:
    """Safe identifiers only, no personal data (spec 10 §7.1), e.g. PROTOCOL_TAS-2026-0001_v1.docx."""
    return f'PROTOCOL_{acceptance.assignment.code}_v{acceptance.version_no}.docx'
