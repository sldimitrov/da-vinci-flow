"""The data for the trainer contract document (docs/documents/01_DOGOVOR_OBUCHITEL..., spec 10 §8).

Only fields the system holds are filled; the rest (ЕГН, IBAN, bank, the
company's signatory, the place of signing, format and volume) stay as the
form's blank lines until those data are added.
"""
from uuid import UUID

from core.models import User
from documents.domain.formatting import document_date, document_money
from shared.domain.dates import business_date
from trainers.models import TrainerContract

TEMPLATE_NAME = 'trainer_contract_v1.docx'


def contract_get(*, user: User, contract_id: UUID) -> TrainerContract | None:
    """The contract with everything its document needs, or None outside the user's company."""
    return (TrainerContract.objects.filter(assignment__company=user.company, pk=contract_id)
            .select_related('assignment__trainer', 'assignment__course', 'assignment__company').first())


def contract_document_context(*, contract: TrainerContract) -> dict:
    assignment = contract.assignment
    trainer, course, company = assignment.trainer, assignment.course, assignment.company
    contact = ' / '.join(value for value in (trainer.email, trainer.phone) if value)
    return {
        'company': {'legal_name': company.legal_name, 'eik': company.eik,
                    'registered_address': company.registered_address},
        'trainer': {'full_name': trainer.full_name, 'address': trainer.address, 'contact': contact or '—'},
        'course': {'code': course.code, 'name': course.name},
        'assignment': {'label': assignment.assignment_label or '—'},
        'period': {'start': document_date(contract.effective_from), 'end': document_date(contract.effective_to)},
        'contract': {
            'number': contract.contract_number,
            # The contract's date is its signing day; a draft shows the form's blank.
            'date': document_date(business_date(contract.signed_at) if contract.signed_at else None),
            'gross_fee': document_money(contract.gross_fee),
            'currency': contract.currency,
            'payment_due_days': str(contract.payment_due_days),
        },
    }


def contract_document_filename(*, contract: TrainerContract) -> str:
    """Safe identifiers only, no personal data (spec 10 §7.1), e.g. CONTRACT_TAS-2026-0001_v1.docx."""
    return f'CONTRACT_{contract.assignment.code}_v{contract.version_no}.docx'
