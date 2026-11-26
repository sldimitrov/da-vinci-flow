"""The data for the insurance declaration document (docs/documents/02_DEKLARACIA..., spec 10 §8).

Answers are printed as the form's checkboxes (☒ chosen, ☐ not). An unanswered
question leaves every box empty and a text answer as the form's dotted blank, so
the paper never claims something the trainer didn't declare (spec 03 §8.2).
"""
from documents.domain.formatting import document_date, document_money
from shared.domain.dates import business_date
from trainers.models import InsuranceDeclaration
from trainers.selectors.assignments import assignment_contract_current

TEMPLATE_NAME = 'insurance_declaration_v2.docx'
DOTS = '·' * 24
CHECKED, EMPTY = '☒', '☐'


def declaration_document_context(*, declaration: InsuranceDeclaration) -> dict:
    assignment = declaration.assignment
    trainer, course, company = assignment.trainer, assignment.course, assignment.company
    contract = assignment_contract_current(assignment=assignment)
    contact = ' / '.join(value for value in (trainer.email, trainer.phone) if value)
    d = declaration
    return {
        'company': {'legal_name': company.legal_name, 'eik': company.eik},
        'contract': {
            'number': contract.contract_number if contract else DOTS,
            'date': document_date(business_date(contract.signed_at)) if contract and contract.signed_at else DOTS,
        },
        'course': {'code': course.code, 'name': course.name},
        'period': {'start': document_date(assignment.service_start_date),
                   'end': document_date(assignment.service_end_date)},
        'trainer': {'full_name': trainer.full_name, 'address': trainer.address, 'contact': contact or DOTS,
                    # RESTRICTED: the full personal number is printed only on the document (spec 09).
                    'personal_id': trainer.personal_id or DOTS},
        'd': {
            'self_insured_basis': d.self_insured_basis or DOTS,
            'self_insured_from': document_date(d.self_insured_from) if d.self_insured_from else DOTS,
            'pension_granted_on': document_date(d.pension_granted_on) if d.pension_granted_on else DOTS,
            'declared_at': document_date(d.declared_at) if d.declared_at else DOTS,
            'declared_place': d.declared_place or DOTS,
        },
        'box': {
            'not_self_insured': _box(d.self_insured is False), 'self_insured': _box(d.self_insured is True),
            'no_pension': _box(d.pensioner is False), 'pension': _box(d.pensioner is True),
            'opt_in_yes': _box(d.pensioner_insurance_opt_in is True),
            'opt_in_no': _box(d.pensioner_insurance_opt_in is False),
            'q4_yes': _box(d.q4_withholding_requested is True), 'q4_no': _box(d.q4_withholding_requested is False),
            'reduced_yes': _box(d.reduced_work_capacity is True), 'reduced_no': _box(d.reduced_work_capacity is False),
        },
        'months': [_month_row(m) for m in declaration.months.all()],
    }


def declaration_document_filename(*, declaration: InsuranceDeclaration) -> str:
    """Safe identifiers only, no personal data (spec 10 §7.1)."""
    return f'INSURANCE_DECLARATION_{declaration.assignment.code}_v{declaration.version_no}.docx'


def _month_row(month) -> dict:
    insured = month.insured_on_other_ground
    if insured:
        income = (document_money(month.other_insurable_income) if month.other_income_known
                  else 'неизвестен' if month.other_income_known is False else DOTS)
        max_reached = month.max_income_declared_reached
        max_boxes = f'{_box(max_reached is True)} Да   {_box(max_reached is False)} Не   {_box(max_reached is None)} Неизвестно'
    else:
        income = '—' if insured is False else DOTS
        max_boxes = f'{EMPTY} Да   {EMPTY} Не   {EMPTY} Неизвестно'
    return {
        'month': month.period_month.strftime('%m.%Y'),
        'insured': f'{_box(insured is True)} Да   {_box(insured is False)} Не',
        'basis': month.other_ground_basis or ('—' if insured is False else DOTS),
        'income': income,
        'max_reached': max_boxes,
    }


def _box(checked: bool) -> str:
    return CHECKED if checked else EMPTY

