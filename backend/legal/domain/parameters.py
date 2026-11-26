"""The typed parameters of a legal rule set (spec 11 §3–4, §9). Pure: no ORM.

Rates are decimal fractions (0.25 = 25%); money is EUR with cents. Every legal value the fee
calculation uses lives here as data, so a change in the law is a new rule-set version, not code.
"""
import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

PARAMETERS_SCHEMA_VERSION = 1


class Cohort:
    """Who a contribution component applies to (spec 11 §15 birth_cohort)."""

    ANY = 'ANY'
    AFTER_1959 = 'AFTER_1959'    # born 1960-01-01 or later
    BEFORE_1960 = 'BEFORE_1960'

    VALUES = (ANY, AFTER_1959, BEFORE_1960)


ROUNDING_POLICIES = ('HALF_UP_CENT',)  # each component amount rounded half up to the cent
RATE_FIELDS = ('recognized_expense_rate', 'advance_tax_rate')
MONEY_FIELDS = ('min_monthly_wage', 'max_monthly_insurable_income')


@dataclass(frozen=True)
class Component:
    """One contribution, split between the person (withheld) and the payer (company cost)."""

    code: str            # DOO_PENSION, DZPO_UPF, HEALTH, …
    label: str           # as printed, e.g. 'Фонд „Пенсии“'
    person_rate: Decimal
    payer_rate: Decimal
    cohort: str = Cohort.ANY


@dataclass(frozen=True)
class RuleParameters:
    recognized_expense_rate: Decimal
    advance_tax_rate: Decimal
    min_monthly_wage: Decimal
    max_monthly_insurable_income: Decimal
    rounding: str
    components: tuple[Component, ...]


@dataclass(frozen=True)
class RuleSetRef:
    """An ACTIVE rule set as the calculation pins it: identity + checksum + parsed values."""

    id: str
    code: str
    version_no: int
    checksum: str
    parameters: RuleParameters


class ParameterError(ValueError):
    """Invalid parameters: `errors` maps a field path to a message."""

    def __init__(self, errors: dict[str, str]):
        super().__init__('; '.join(f'{k}: {v}' for k, v in errors.items()))
        self.errors = errors


def parameters_parse(data: dict) -> RuleParameters:
    errors: dict[str, str] = {}

    def number(path, value, *, rate):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError):
            errors[path] = 'Не е число.'
            return Decimal('0')
        if not result.is_finite() or result < 0 or (rate and result > 1):
            errors[path] = 'Трябва да е между 0 и 100%.' if rate else 'Не може да е отрицателно.'
        return result

    values = {}
    for name in RATE_FIELDS + MONEY_FIELDS:
        if name not in data:
            errors[name] = 'Липсва.'
            values[name] = Decimal('0')
        else:
            values[name] = number(name, data[name], rate=name in RATE_FIELDS)

    rounding = data.get('rounding')
    if rounding not in ROUNDING_POLICIES:
        errors['rounding'] = f'Позволено: {", ".join(ROUNDING_POLICIES)}.'

    components = []
    raw_components = data.get('components')
    if not isinstance(raw_components, list) or not raw_components:
        errors['components'] = 'Нужна е поне една осигуровка.'
        raw_components = []
    seen = set()
    for index, raw in enumerate(raw_components):
        path = f'components.{index}'
        if not isinstance(raw, dict):
            errors[path] = 'Невалиден запис.'
            continue
        code = str(raw.get('code') or '').strip()
        label = str(raw.get('label') or '').strip()
        cohort = raw.get('cohort', Cohort.ANY)
        if not code:
            errors[f'{path}.code'] = 'Липсва код.'
        if not label:
            errors[f'{path}.label'] = 'Липсва наименование.'
        if cohort not in Cohort.VALUES:
            errors[f'{path}.cohort'] = f'Позволено: {", ".join(Cohort.VALUES)}.'
        if (code, cohort) in seen:
            errors[f'{path}.code'] = 'Повторена осигуровка за същата група.'
        seen.add((code, cohort))
        components.append(Component(
            code=code, label=label, cohort=cohort,
            person_rate=number(f'{path}.person_rate', raw.get('person_rate'), rate=True),
            payer_rate=number(f'{path}.payer_rate', raw.get('payer_rate'), rate=True),
        ))

    if errors:
        raise ParameterError(errors)
    return RuleParameters(rounding=rounding, components=tuple(components), **values)


def parameters_dump(parameters: RuleParameters) -> dict:
    """Canonical JSON: Decimals as strings, fixed key order (the checksum depends on it)."""
    return {
        **{name: str(getattr(parameters, name)) for name in RATE_FIELDS + MONEY_FIELDS},
        'rounding': parameters.rounding,
        'components': [{'code': c.code, 'label': c.label, 'cohort': c.cohort,
                        'person_rate': str(c.person_rate), 'payer_rate': str(c.payer_rate)}
                       for c in parameters.components],
    }


def parameters_checksum(parameters: RuleParameters) -> str:
    canonical = json.dumps(parameters_dump(parameters), sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()
