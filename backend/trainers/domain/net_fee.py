"""From the trainer's gross fee to the net amount and the company's cost (spec 11 §6–11; ADR-0003). Pure.

Every legal number (expense rate, thresholds, contribution rates, tax rate, rounding) comes from the
rule set passed in for each service month (insurance) and for the planned payment date (tax).

Pipeline per spec 11 §6:
1. allocation — the whole gross in the last service month (decided 2026-11-05: the fee is for the last
   month of the work), or the accountant's month amounts; the earlier months stay in the result with 0;
2. per month: recognized expenses, income after them;
3. applicability — self-insured: none; insured elsewhere: always; otherwise only from the minimum
   wage up (spec 11 §8);
4. ceiling — the monthly maximum minus other insurable income (spec 11 §10);
5. contribution components — person (withheld) and payer (company cost), each rounded;
6. advance tax — none for a self-insured person, none in Q4 without a written request (spec 11 §11);
7. totals: net = gross − personal contributions − tax; company cost = gross + payer contributions.
"""
import datetime
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from legal.domain.parameters import Cohort, RuleSetRef

ENGINE_VERSION = 'net-fee-1'
CENT = Decimal('0.01')
ZERO = Decimal('0.00')


class Applicability:
    REQUIRED = 'REQUIRED'
    SELF_INSURED = 'SELF_INSURED'          # the person insures themselves; the payer withholds nothing
    BELOW_MIN_WAGE = 'BELOW_MIN_WAGE'      # not insured elsewhere and under the minimum wage
    MAX_REACHED = 'MAX_REACHED'            # no room left under the monthly maximum
    NO_INCOME = 'NO_INCOME'                # no part of the fee falls in this month (e.g. LAST_MONTH)


class TaxReason:
    WITHHELD = 'WITHHELD'
    SELF_INSURED_RECIPIENT = 'SELF_INSURED_RECIPIENT'
    Q4_NO_REQUEST = 'Q4_NO_REQUEST'


class Allocation:
    LAST_MONTH = 'LAST_MONTH'              # the default since 2026-11-05
    EQUAL_MONTH = 'EQUAL_MONTH'            # the default before; only on calculations made until then
    ACCOUNTANT_MANUAL = 'ACCOUNTANT_MANUAL'


@dataclass(frozen=True)
class MonthFacts:
    """One service month from the confirmed declaration."""

    month: datetime.date
    insured_elsewhere: bool | None
    other_income: Decimal | None     # None = unknown
    max_reached: bool | None


@dataclass(frozen=True)
class NetFeeInput:
    gross: Decimal
    months: tuple[MonthFacts, ...]
    self_insured: bool | None
    q4_withholding_requested: bool | None
    birth_cohort: str | None             # Cohort.AFTER_1959 / BEFORE_1960; None = birth date unknown
    payment_date: datetime.date
    rules_by_month: dict                 # month → RuleSetRef | None
    tax_rules: RuleSetRef | None
    month_amounts: tuple[Decimal, ...] | None = None   # the accountant's split; None = equal


@dataclass(frozen=True)
class ComponentAmount:
    code: str
    label: str
    person_rate: Decimal
    payer_rate: Decimal
    person_amount: Decimal
    payer_amount: Decimal


@dataclass(frozen=True)
class MonthResult:
    month: datetime.date
    amount: Decimal
    expense_rate: Decimal
    expenses: Decimal
    after_expenses: Decimal
    applicability: str
    insurable_base: Decimal
    capped: bool                         # the base was cut to the monthly maximum
    components: tuple[ComponentAmount, ...]
    rules: RuleSetRef


@dataclass(frozen=True)
class NetFeeResult:
    gross: Decimal
    allocation: str
    months: tuple[MonthResult, ...]
    recognized_expenses: Decimal
    after_expenses: Decimal
    insurable_base: Decimal
    employee_contributions: Decimal
    employer_contributions: Decimal
    tax_rate: Decimal
    tax_base: Decimal
    withheld_tax: Decimal
    tax_reason: str
    net_amount: Decimal
    employer_total_cost: Decimal
    payment_date: datetime.date
    tax_rules: RuleSetRef


class NetFeeBlocked(Exception):
    """The net amount can't be calculated yet; `codes` say why (spec 11 §18)."""

    def __init__(self, codes: list[str]):
        super().__init__(', '.join(codes))
        self.codes = codes


def net_fee_calculate(data: NetFeeInput) -> NetFeeResult:
    blockers = _input_blockers(data)
    if blockers:
        raise NetFeeBlocked(blockers)

    allocation = Allocation.ACCOUNTANT_MANUAL if data.month_amounts is not None else Allocation.LAST_MONTH
    amounts = data.month_amounts if data.month_amounts is not None else last_month(data.gross, len(data.months))
    months = []
    for facts, amount in zip(data.months, amounts):
        month, error = _month(facts, amount, data.rules_by_month[facts.month], data.self_insured, data.birth_cohort)
        if error:
            blockers.append(error)
        months.append(month)
    if blockers:
        raise NetFeeBlocked(sorted(set(blockers)))

    tax_params = data.tax_rules.parameters
    after_expenses = sum((m.after_expenses for m in months), ZERO)
    person = sum((c.person_amount for m in months for c in m.components), ZERO)
    payer = sum((c.payer_amount for m in months for c in m.components), ZERO)
    tax_base = after_expenses - person
    if data.self_insured:
        reason, tax = TaxReason.SELF_INSURED_RECIPIENT, ZERO
    elif _quarter(data.payment_date) == 4 and not data.q4_withholding_requested:
        reason, tax = TaxReason.Q4_NO_REQUEST, ZERO
    else:
        reason, tax = TaxReason.WITHHELD, _round(tax_base * tax_params.advance_tax_rate)

    return NetFeeResult(
        gross=data.gross, allocation=allocation, months=tuple(months),
        recognized_expenses=sum((m.expenses for m in months), ZERO), after_expenses=after_expenses,
        insurable_base=sum((m.insurable_base for m in months), ZERO),
        employee_contributions=person, employer_contributions=payer,
        tax_rate=tax_params.advance_tax_rate, tax_base=tax_base, withheld_tax=tax, tax_reason=reason,
        net_amount=data.gross - person - tax, employer_total_cost=data.gross + payer,
        payment_date=data.payment_date, tax_rules=data.tax_rules,
    )


def last_month(gross: Decimal, count: int) -> list[Decimal]:
    """The whole gross in the last service month, 0 in the months before it."""
    return [ZERO] * (count - 1) + [gross]


def birth_cohort(birth_date: datetime.date | None) -> str | None:
    if birth_date is None:
        return None
    return Cohort.AFTER_1959 if birth_date >= datetime.date(1960, 1, 1) else Cohort.BEFORE_1960


def _input_blockers(data: NetFeeInput) -> list[str]:
    blockers = []
    if not data.months:
        blockers.append('INSURANCE_FACTS_INCOMPLETE')
    if data.tax_rules is None or any(data.rules_by_month.get(m.month) is None for m in data.months):
        blockers.append('LEGAL_RULE_NOT_FOUND')
    if data.self_insured is None or any(m.insured_elsewhere is None for m in data.months):
        blockers.append('INSURANCE_FACTS_INCOMPLETE')
    if data.month_amounts is not None and (
        len(data.month_amounts) != len(data.months) or sum(data.month_amounts, ZERO) != data.gross
        or any(a < 0 for a in data.month_amounts)
    ):
        blockers.append('ALLOCATION_SUM_MISMATCH')
    return blockers


def _month(facts: MonthFacts, amount: Decimal, rules: RuleSetRef, self_insured: bool,
           cohort: str | None) -> tuple[MonthResult, str | None]:
    params = rules.parameters
    expenses = _round(amount * params.recognized_expense_rate)
    after = amount - expenses
    error, capped, components = None, False, ()

    if amount == 0:
        applicability, base = Applicability.NO_INCOME, ZERO
    elif self_insured:
        applicability, base = Applicability.SELF_INSURED, ZERO
    elif not facts.insured_elsewhere and after < params.min_monthly_wage:
        applicability, base = Applicability.BELOW_MIN_WAGE, ZERO
    else:
        if not facts.insured_elsewhere:
            headroom = params.max_monthly_insurable_income
        elif facts.max_reached:
            headroom = ZERO
        elif facts.other_income is None:
            headroom, error = ZERO, 'OTHER_INCOME_UNKNOWN'
        else:
            headroom = max(ZERO, params.max_monthly_insurable_income - facts.other_income)
        base = min(after, headroom)
        capped = base < after
        applicability = Applicability.MAX_REACHED if base == 0 else Applicability.REQUIRED
        if base > 0:
            if cohort is None:
                error = 'BIRTH_DATE_MISSING'
            elif not any(c.cohort == cohort for c in params.components):
                error = 'BIRTH_COHORT_UNSUPPORTED'
            components = tuple(
                ComponentAmount(code=c.code, label=c.label, person_rate=c.person_rate, payer_rate=c.payer_rate,
                                person_amount=_round(base * c.person_rate), payer_amount=_round(base * c.payer_rate))
                for c in params.components if c.cohort in (Cohort.ANY, cohort)
            )

    return MonthResult(month=facts.month, amount=amount, expense_rate=params.recognized_expense_rate,
                       expenses=expenses, after_expenses=after, applicability=applicability,
                       insurable_base=base, capped=capped, components=components, rules=rules), error


def _round(value: Decimal) -> Decimal:
    """HALF_UP_CENT, the only rounding policy rule sets allow so far (legal.domain.parameters)."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _quarter(day: datetime.date) -> int:
    return (day.month - 1) // 3 + 1
