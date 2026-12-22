"""D1 and D6 from approved calculations (UC-B9, decided 2026-11-05, revised 2026-11-17). Pure.

MVP: the official NAP forms (образец 1 and 6) filled in as Excel, plus the source rows for traceability;
no compliance batches (spec 03 §11 stays for later). The numbers are read from each calculation's stored
net snapshot, so the forms show exactly what was approved.

Revised 2026-11-17 after the accountant's guide (D1 / D6 for trainers on civil contracts):
- only service months with contributions go into D1 / D6 (applicability REQUIRED); a fee without
  contributions (below the minimum wage, self-insured, maximum reached) has no D1 and adds nothing to D6;
- D1: one form per person and service month, summed over that person's fees (not per course);
- D6: the contributions per fund (person + payer) added up per service month; field 18 is the last day
  of the payment month; field 8 is payment type 4;
- every D6 column must equal the sum of the D1 forms of the same month (checked before export).
Which fees are in the export (paid only) is the selector's job.
"""
import calendar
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

# NAP form codes for a fee under a civil contract (Наредба Н-13, приложение 4 — указания за образци 1 и 6;
# confirmed by the accountant's guide, 2026-11-17). Codes of the 2024 forms, not legal rates: a new form
# version gets a new template and checks these again.
NAP_INSURED_TYPE_CIVIL = '14'    # D1 т. 12 „Вид осигурен“: работещ без трудово правоотношение
NAP_PAYMENT_TYPE_CIVIL = '4'     # D6 т. 8 „Вид плащане“: вноски за лица по договори без трудово правоотношение
# D1 т. 1 „Код корекция“: 0 = original declaration (confirmed by the accountant's filled-in example,
# 2026-12-06). The export has no corrections (UC-B9), so every D1 it makes is an original.
NAP_CORRECTION_CODE_ORIGINAL = '0'


@dataclass(frozen=True)
class ReportSource:
    """One approved calculation, with what the reports print about it."""

    trainer_id: str                      # one D1 per person and month, over all their fees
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
    paid: bool = True                    # False: approved but not paid yet, a forecast (preview only)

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
    insured_type: str = NAP_INSURED_TYPE_CIVIL
    correction_code: str = NAP_CORRECTION_CODE_ORIGINAL


@dataclass(frozen=True)
class D6Column:
    """One column of D6 (образец 6): the company's contributions for one service month."""

    month: datetime.date
    pension: Decimal
    upf: Decimal
    health: Decimal
    payment_date: datetime.date          # т. 18: the last day of the payment month
    payment_type: str = NAP_PAYMENT_TYPE_CIVIL

    @property
    def total(self) -> Decimal:
        return self.pension + self.upf + self.health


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
    service_months: list[datetime.date]   # months with income
    payment_date: datetime.date
    contract_signed: bool
    calculation_version: int
    assignment_status: str
    is_forecast: bool                     # approved, not paid yet: not in the files
    in_d1: bool                           # has contributions, so a D1 / a share of D6


def preview_rows(sources: list[ReportSource]) -> list[PreviewRow]:
    """The fees of the month, in the same order as the D1 forms."""
    return [
        PreviewRow(
            assignment_code=source.assignment_code, course_name=source.course_name, trainer_name=source.trainer_name,
            service_months=[_day(m) for m in _months_with_income(source)],
            payment_date=source.payment_date, contract_signed=source.contract_signed,
            calculation_version=source.calculation_version, assignment_status=source.assignment_status,
            is_forecast=not source.paid, in_d1=bool(_months_with_contributions(source)),
        )
        for source in _sorted(sources)
    ]


def d1_forms(sources: list[ReportSource]) -> list[D1Form]:
    """One form per person and service month with contributions, summed over the person's fees."""
    by_person: dict[tuple[str, datetime.date], dict] = {}
    for source in _sorted(sources):
        for month in _months_with_contributions(source):
            entry = by_person.setdefault((source.trainer_id, _day(month)), {
                'source': source, 'base': ZERO, 'funds': {'pension': Split(), 'upf': Split(), 'health': Split()}})
            entry['base'] += Decimal(month['insurable_base'])
            for name, split in _funds(month).items():
                entry['funds'][name] += split
    forms = []
    people = list(dict.fromkeys(trainer_id for trainer_id, _ in by_person))   # in surname order
    for (_, day), entry in sorted(by_person.items(), key=lambda item: (people.index(item[0][0]), item[0][1])):
        source, funds = entry['source'], entry['funds']
        forms.append(D1Form(
            sheet_title=f'{source.trainer_last_name} {day:%m.%Y}',
            month=day,
            personal_id=source.personal_id,
            last_name=source.trainer_last_name,
            initials=''.join(n[0].upper() for n in (source.trainer_first_name, source.trainer_middle_name) if n),
            insurable_base=entry['base'],
            pension=funds['pension'], upf=funds['upf'], health=funds['health'],
        ))
    return forms


def d6_columns(sources: list[ReportSource], *, payment_month: datetime.date) -> list[D6Column]:
    """One column per service month with contributions, in month order; all paid in `payment_month`."""
    payment_date = payment_month.replace(day=calendar.monthrange(payment_month.year, payment_month.month)[1])
    by_month: dict[datetime.date, dict[str, Split]] = {}
    for source in sources:
        for month in _months_with_contributions(source):
            funds = by_month.setdefault(_day(month), {'pension': Split(), 'upf': Split(), 'health': Split()})
            for name, split in _funds(month).items():
                funds[name] += split
    return [
        D6Column(month=day, pension=funds['pension'].total, upf=funds['upf'].total, health=funds['health'].total,
                 payment_date=payment_date)
        for day, funds in sorted(by_month.items())
    ]


def d6_matches_d1_check(forms: list[D1Form], columns: list[D6Column]) -> None:
    """Every D6 column must equal its month's D1 forms, fund by fund (person + payer)."""
    expected: dict[datetime.date, tuple[Decimal, Decimal, Decimal]] = {}
    for form in forms:
        pension, upf, health = expected.get(form.month, (ZERO, ZERO, ZERO))
        expected[form.month] = (pension + form.pension.total, upf + form.upf.total, health + form.health.total)
    actual = {c.month: (c.pension, c.upf, c.health) for c in columns}
    wrong = sorted(str(m) for m in set(actual) | set(expected) if actual.get(m) != expected.get(m))
    if wrong:
        raise DomainError('COMPLIANCE_D6_D1_MISMATCH', 'The D6 totals do not match the D1 forms.',
                          details={'months': wrong}, http_status=409)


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
        Column('В D1 / D6'),
        Column('Дата на плащане', number_format=DATE),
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
                'Да' if _has_contributions(month) else 'Не', source.payment_date, 'Да' if source.contract_signed else 'Не',
                source.calculation_version, f'{month["rule"]["code"]} v{month["rule"]["version_no"]}',
            ])
    return SourceTable(sheet_title='Данни', columns=columns, rows=rows)


def _sorted(sources: list[ReportSource]) -> list[ReportSource]:
    return sorted(sources, key=lambda s: (s.trainer_last_name, s.trainer_first_name, s.trainer_id,
                                          s.assignment_code))


def _day(month: dict) -> datetime.date:
    return datetime.date.fromisoformat(month['month'])


def _months_with_income(source: ReportSource) -> list[dict]:
    """The service months the fee was allocated to; with the default (LAST_MONTH) only the last one."""
    return [m for m in source.net_snapshot['months'] if Decimal(m['amount']) != 0]


def _has_contributions(month: dict) -> bool:
    """The company insures the person for this month (no D1 / D6 for below minimum wage, self-insured, …)."""
    return month['applicability'] == Applicability.REQUIRED and Decimal(month['amount']) != 0


def _months_with_contributions(source: ReportSource) -> list[dict]:
    return [m for m in source.net_snapshot['months'] if _has_contributions(m)]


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
