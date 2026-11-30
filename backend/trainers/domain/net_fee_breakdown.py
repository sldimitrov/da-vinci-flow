"""The net fee result as a stored snapshot (spec 11 §17.1) and as "where each euro goes" rows. Pure.

The rows are built from the snapshot, so a stored calculation always shows exactly what was approved
and the preview uses the same code. Labels, rates and reasons are decided here; the UI only renders.
"""
from decimal import Decimal

from trainers.domain.net_fee import ENGINE_VERSION, Applicability, NetFeeResult, TaxReason

TOTAL_FIELDS = ('gross', 'recognized_expenses', 'after_expenses', 'insurable_base', 'employee_contributions',
                'employer_contributions', 'tax_base', 'withheld_tax', 'net_amount', 'employer_total_cost')

BASE_NOTES = {
    Applicability.SELF_INSURED: 'Самоосигуряващо се лице — внася осигуровките си само.',
    Applicability.BELOW_MIN_WAGE: 'Доходът след НПР е под минималната работна заплата — не се удържат '
                                  'осигуровки (здравните вноски са за сметка на лицето).',
    Applicability.MAX_REACHED: 'Достигнат е максималният осигурителен доход от друго основание.',
    Applicability.NO_INCOME: 'Няма доход за този месец — хонорарът е в последния месец на работата.',
}
TAX_NOTES = {
    TaxReason.SELF_INSURED_RECIPIENT: 'Самоосигуряващо се лице — внася авансовия данък само.',
    TaxReason.Q4_NO_REQUEST: 'Плащане през IV тримесечие без писмено искане — данъкът не се удържа.',
}


def net_fee_snapshot(result: NetFeeResult) -> dict:
    return {
        'engine_version': ENGINE_VERSION,
        'allocation': result.allocation,
        'payment_date': result.payment_date.isoformat(),
        'tax_rule': _rule(result.tax_rules),
        'tax_rate': str(result.tax_rate),
        'tax_reason': result.tax_reason,
        'totals': {name: str(getattr(result, name)) for name in TOTAL_FIELDS},
        'months': [{
            'month': m.month.isoformat(), 'amount': str(m.amount), 'expense_rate': str(m.expense_rate),
            'expenses': str(m.expenses), 'after_expenses': str(m.after_expenses),
            'applicability': m.applicability, 'insurable_base': str(m.insurable_base), 'capped': m.capped,
            'rule': _rule(m.rules),
            'components': [{'code': c.code, 'label': c.label, 'person_rate': str(c.person_rate),
                            'payer_rate': str(c.payer_rate), 'person_amount': str(c.person_amount),
                            'payer_amount': str(c.payer_amount)} for c in m.components],
        } for m in result.months],
    }


def net_fee_rows(snapshot: dict) -> dict:
    """{'totals': rows, 'months': [{'month', 'rows'}]}; a row is
    {key, label, rate_percent, amount, kind, note}, kind ∈ amount/deduction/subtotal/total/payer/note."""
    months = snapshot['months']
    totals = snapshot['totals']
    rows = [
        _row('gross', 'Брутно възнаграждение', totals['gross'], 'amount'),
        _row('recognized_expenses', 'Нормативно признати разходи', totals['recognized_expenses'], 'deduction',
             rate=_same(m['expense_rate'] for m in months)),
        _row('after_expenses', 'Доход след НПР', totals['after_expenses'], 'subtotal'),
        _row('insurable_base', 'Осигурителен доход', totals['insurable_base'], 'subtotal', note=_base_note(months)),
        *_person_rows(months),
        _row('tax_base', 'Данъчна основа', totals['tax_base'], 'subtotal'),
        _row('withheld_tax', 'Авансов данък', totals['withheld_tax'], 'deduction', rate=snapshot['tax_rate'],
             note=TAX_NOTES.get(snapshot['tax_reason'])),
        _row('net_amount', 'Нето за изплащане', totals['net_amount'], 'total'),
        *_payer_rows(months, totals['employer_contributions']),
        _row('employer_total_cost', 'Общ разход за възложителя', totals['employer_total_cost'], 'total'),
    ]
    return {'totals': rows, 'months': [{'month': m['month'], 'rows': _month_rows(m)} for m in months]}


def _month_rows(month: dict) -> list[dict]:
    payer = sum((Decimal(c['payer_amount']) for c in month['components']), Decimal('0.00'))
    return [
        _row('gross', 'Възнаграждение за месеца', month['amount'], 'amount'),
        _row('recognized_expenses', 'Нормативно признати разходи', month['expenses'], 'deduction',
             rate=month['expense_rate']),
        _row('after_expenses', 'Доход след НПР', month['after_expenses'], 'subtotal'),
        _row('insurable_base', 'Осигурителен доход', month['insurable_base'], 'subtotal', note=_base_note([month])),
        *_person_rows([month]),
        *_payer_rows([month], str(payer)),
    ]


def _person_rows(months: list[dict]) -> list[dict]:
    components = _components(months)
    if not components:
        return [_row('employee_contributions', 'Осигуровки за сметка на лицето', '0.00', 'deduction',
                     note='Не се удържат — вижте „Осигурителен доход“.')]
    return [_row(f'person_{code}', c['label'], str(c['person_amount']), 'deduction', rate=c['person_rate'])
            for code, c in components.items()]


def _payer_rows(months: list[dict], total: str) -> list[dict]:
    components = _components(months)
    rows = [_row(f'payer_{code}', f'{c["label"]} — за сметка на възложителя', str(c['payer_amount']), 'payer',
                 rate=c['payer_rate']) for code, c in components.items()]
    rates = [c['payer_rate'] for c in components.values()]
    total_rate = None if not rates or None in rates else str(sum((Decimal(r) for r in rates), Decimal('0')))
    rows.append(_row('employer_contributions', 'Осигуровки за сметка на възложителя', total, 'payer',
                     rate=total_rate))
    return rows


def _components(months: list[dict]) -> dict:
    """The components summed over the months, in first-seen order; a rate that differs between months is None."""
    found: dict = {}
    for month in months:
        for c in month['components']:
            entry = found.setdefault(c['code'], {'label': c['label'], 'person_rate': c['person_rate'],
                                                 'payer_rate': c['payer_rate'], 'person_amount': Decimal('0.00'),
                                                 'payer_amount': Decimal('0.00')})
            entry['person_amount'] += Decimal(c['person_amount'])
            entry['payer_amount'] += Decimal(c['payer_amount'])
            if entry['person_rate'] != c['person_rate']:
                entry['person_rate'] = None
            if entry['payer_rate'] != c['payer_rate']:
                entry['payer_rate'] = None
    return found


def _base_note(months: list[dict]) -> str | None:
    # Months without income don't decide the note for the fee (unless there is nothing else).
    months = [m for m in months if m['applicability'] != Applicability.NO_INCOME] or months
    kinds = {m['applicability'] for m in months}
    if len(kinds) == 1 and next(iter(kinds)) in BASE_NOTES:
        return BASE_NOTES[next(iter(kinds))]
    if len(kinds) > 1:
        return 'Различно по месеци — вижте разбивката по месеци.'
    if any(m['capped'] for m in months):
        return 'Ограничен до максималния месечен осигурителен доход.'
    return None


def _same(values) -> str | None:
    distinct = set(values)
    return distinct.pop() if len(distinct) == 1 else None


def _row(key: str, label: str, amount: str, kind: str, *, rate: str | None = None, note: str | None = None) -> dict:
    return {'key': key, 'label': label, 'amount': amount, 'kind': kind,
            'rate_percent': _percent(rate), 'note': note}


def _percent(rate: str | None) -> str | None:
    """'0.0658' → '6.58' (a display value; the UI adds the % sign)."""
    if rate is None:
        return None
    value = (Decimal(rate) * 100).normalize()
    return format(value, 'f')


def _rule(rules) -> dict:
    return {'id': rules.id, 'code': rules.code, 'version_no': rules.version_no, 'checksum': rules.checksum}
