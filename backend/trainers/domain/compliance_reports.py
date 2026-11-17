"""D1 and D6 from approved calculations (UC-B9, decided 2026-11-05). Pure.

MVP: the official NAP forms (образец 1 and 6) filled in as Excel, plus the source rows for traceability;
no compliance batches (spec 03 §11 stays for later). The numbers are read from each calculation's stored
net snapshot, so the forms show exactly what was approved. NAP codes (type of insured person, correction,
payment type, …) are not in the legal rules, so they are left blank for the accountant, never invented.

- D1: one form per person and service month with income (spec 03 §11.2). By default the whole fee is in
  the last service month (2026-11-05), so that is one form per fee.
- D6: the contributions per fund added up per service month (spec 03 §11.3).
"""
import datetime
from dataclasses import dataclass, field
from decimal import Decimal

from documents.services.spreadsheet import Column
from shared.domain.errors import DomainError
from trainers.domain.net_fee import Applicability

ZERO = Decimal('0.00')
MONEY = '#,##0.00'
DATE = 'DD.MM.YYYY'
MONTH = 'MM.YYYY'

APPLICABILITY_LABELS = {
    Applicability.REQUIRED: 'Осигурява се',
    Applicability.SELF_INSURED: 'Самоосигуряващо се лице',
    Applicability.BELOW_MIN_WAGE: 'Под минималната работна заплата',
    Applicability.MAX_REACHED: 'Достигнат максимален осигурителен доход',
    Applicability.NO_INCOME: 'Няма доход за месеца',
}
ID_TYPE_LABELS = {'EGN': 'ЕГН', 'LNCH': 'ЛНЧ'}

# Which box of the forms a contribution component goes to, by the component code of the legal rules.
# D1: 22 (ДОО without ТЗПБ), 26 (УПФ), 22.1 (health on the amount in 21). D6: 10, 12, 14.
FORM_FUNDS = {'DOO_PENSION': 'pension', 'DZPO_UPF': 'upf', 'HEALTH': 'health'}


@dataclass(frozen=True)
class ReportSource:
    """One approved calculation, with what the reports print about it."""

    assignment_code: str
    course_name: str
    trainer_first_name: str
    trainer_middle_name: str | None
    trainer_last_name: str
    personal_id_type: str | None
    personal_id: str | None
    contract_signed: bool
    calculation_version: int
    payment_date: datetime.date          # actual once marked paid (ADR-0004), else planned
    net_snapshot: dict
    assignment_status: str = ''

    @property
    def trainer_name(self) -> str:
        return ' '.join(p for p in (self.trainer_first_name, self.trainer_middle_name, self.trainer_last_name) if p)


@dataclass(frozen=True)
class Split:
    """A contribution split into the payer's and the insured person's part."""

    payer: Decimal = ZERO
    person: Decimal = ZERO

    def __add__(self, other: 'Split') -> 'Split':
        return Split(self.payer + other.payer, self.person + other.person)

    @property
    def total(self) -> Decimal:
        return self.payer + self.person


@dataclass(frozen=True)
class D1Form:
    """The data of one D1 (образец 1): one person, one month."""

    sheet_title: str
    month: datetime.date
    personal_id: str | None
    last_name: str
    initials: str
    insurable_base: Decimal
    pension: Split
    upf: Split
    health: Split


@dataclass(frozen=True)
class D6Column:
    """One column of D6 (образец 6): the company's contributions for one month."""

    month: datetime.date
    pension: Decimal
    upf: Decimal
    health: Decimal
    payment_date: datetime.date | None   # left blank when the fees of the month are paid on different days


@dataclass(frozen=True)
class SourceTable:
    sheet_title: str
    columns: list[Column]
    rows: list[list] = field(default_factory=list)


@dataclass(frozen=True)
class PreviewRow:
    """One fee in the month's export, without personal data: what the Отчетност page lists."""

    assignment_code: str
    course_name: str
    trainer_name: str
    service_months: list[datetime.date]   # one D1 form each
    payment_date: datetime.date
    contract_signed: bool
    calculation_version: int
    assignment_status: str


def preview_rows(sources: list[ReportSource]) -> list[PreviewRow]:
    """The fees in the export, in the same order as the D1 forms."""
    return [
        PreviewRow(
            assignment_code=source.assignment_code, course_name=source.course_name, trainer_name=source.trainer_name,
            service_months=[datetime.date.fromisoformat(m['month']) for m in _months_with_income(source)],
            payment_date=source.payment_date, contract_signed=source.contract_signed,
            calculation_version=source.calculation_version, assignment_status=source.assignment_status,
        )
        for source in _sorted(sources)
    ]


def d1_forms(sources: list[ReportSource]) -> list[D1Form]:
    forms = []
    for source in _sorted(sources):
        for month in _months_with_income(source):
            funds = _funds(month)
            day = datetime.date.fromisoformat(month['month'])
            forms.append(D1Form(
                sheet_title=f'{source.assignment_code} {day:%m.%Y}',
                month=day,
                personal_id=source.personal_id,
                last_name=source.trainer_last_name,
                initials=''.join(n[0].upper() for n in (source.trainer_first_name, source.trainer_middle_name) if n),
                insurable_base=Decimal(month['insurable_base']),
                pension=funds['pension'], upf=funds['upf'], health=funds['health'],
            ))
    return forms


def d6_columns(sources: list[ReportSource]) -> list[D6Column]:
    """One column per service month with income, in month order."""
    by_month: dict[datetime.date, dict] = {}
    for source in sources:
        for month in _months_with_income(source):
            day = datetime.date.fromisoformat(month['month'])
            entry = by_month.setdefault(day, {'funds': {'pension': Split(), 'upf': Split(), 'health': Split()},
                                              'payment_dates': set()})
            for name, split in _funds(month).items():
                entry['funds'][name] += split
            entry['payment_dates'].add(source.payment_date)
    return [
        D6Column(month=day, pension=entry['funds']['pension'].total, upf=entry['funds']['upf'].total,
                 health=entry['funds']['health'].total,
                 payment_date=next(iter(entry['payment_dates'])) if len(entry['payment_dates']) == 1 else None)
        for day, entry in sorted(by_month.items())
    ]


def source_table(sources: list[ReportSource]) -> SourceTable:
    """Every service month with income as a row: where each number on the forms comes from."""
    components = _component_labels(sources)
    columns = [
        Column('Възлагане'), Column('Курс'), Column('Обучител'), Column('Документ'), Column('ЕГН / ЛНЧ'),
        Column('Месец на услугата', number_format=MONTH),
        Column('Възнаграждение за месеца', number_format=MONEY),
        Column('Нормативно признати разходи', number_format=MONEY),
        Column('Доход след НПР', number_format=MONEY),
        Column('Осигурителен доход', number_format=MONEY),
        Column('Основание'),
        *[Column(f'{label} — лице', number_format=MONEY) for label in components.values()],
        *[Column(f'{label} — възложител', number_format=MONEY) for label in components.values()],
        Column('Осигуровки — лице', number_format=MONEY),
        Column('Осигуровки — възложител', number_format=MONEY),
        Column('Планирана дата на плащане', number_format=DATE),
        Column('Договорът е подписан'),
        Column('Изчисление (версия)'),
        Column('Правни правила'),
    ]
    rows = []
    for source in _sorted(sources):
        for month in _months_with_income(source):
            amounts = {c['code']: c for c in month['components']}
            person = [_amount(amounts, code, 'person_amount') for code in components]
            payer = [_amount(amounts, code, 'payer_amount') for code in components]
            rows.append([
                source.assignment_code, source.course_name, source.trainer_name,
                ID_TYPE_LABELS.get(source.personal_id_type or ''), source.personal_id,
                datetime.date.fromisoformat(month['month']),
                Decimal(month['amount']), Decimal(month['expenses']), Decimal(month['after_expenses']),
                Decimal(month['insurable_base']), _basis(month),
                *person, *payer, sum(person, ZERO), sum(payer, ZERO),
                source.payment_date, 'Да' if source.contract_signed else 'Не',
                source.calculation_version, f'{month["rule"]["code"]} v{month["rule"]["version_no"]}',
            ])
    return SourceTable(sheet_title='Данни', columns=columns, rows=rows)


def _sorted(sources: list[ReportSource]) -> list[ReportSource]:
    return sorted(sources, key=lambda s: (s.trainer_last_name, s.trainer_first_name, s.assignment_code))


def _months_with_income(source: ReportSource) -> list[dict]:
    """The service months the fee was allocated to; with the default (LAST_MONTH) only the last one."""
    return [m for m in source.net_snapshot['months'] if Decimal(m['amount']) != 0]


def _funds(month: dict) -> dict[str, Split]:
    funds = {'pension': Split(), 'upf': Split(), 'health': Split()}
    for c in month['components']:
        name = FORM_FUNDS.get(c['code'])
        if name is None:
            # A new component in the legal rules needs its box on the forms first; never drop money silently.
            raise DomainError('COMPLIANCE_COMPONENT_UNMAPPED',
                              f'The contribution "{c["label"]}" has no place on the D1 / D6 forms yet.',
                              details={'component': c['code']}, http_status=409)
        funds[name] += Split(Decimal(c['payer_amount']), Decimal(c['person_amount']))
    return funds


def _component_labels(sources: list[ReportSource]) -> dict[str, str]:
    """Every contribution component found, code → label, in first-seen order."""
    found: dict[str, str] = {}
    for source in sources:
        for month in source.net_snapshot['months']:
            for c in month['components']:
                found.setdefault(c['code'], c['label'])
    return found


def _amount(components: dict, code: str, name: str) -> Decimal:
    component = components.get(code)
    return Decimal(component[name]) if component else ZERO


def _basis(month: dict) -> str:
    label = APPLICABILITY_LABELS.get(month['applicability'], month['applicability'])
    return f'{label} (до максимума)' if month['capped'] else label
