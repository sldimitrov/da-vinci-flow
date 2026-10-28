"""Insurance declaration rules (spec 03 §8; form docs/documents/02_...). Pure: no ORM.

"No guessing" (spec 03 §8.2): an unanswered fact is never read as "no" or 0.
A draft may be saved half filled; confirming needs every required answer.
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal

from core.rbac import Perm
from trainers.domain.choices import AssignmentStatus as S
from trainers.domain.choices import DeclarationStatus

# The declaration can be filled once a contract exists and until the fee is calculated (and never when cancelled).
OPEN_STATUSES = frozenset({S.CONTRACT_READY, S.CONTRACTED, S.ACTIVE, S.COMPLETED, S.ACCEPTED})


def service_months(start: datetime.date, end: datetime.date) -> list[datetime.date]:
    """First day of every calendar month the service period touches (spec 03 §8.1)."""
    months, current = [], start.replace(day=1)
    while current <= end:
        months.append(current)
        current = (current.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
    return months


@dataclass(frozen=True)
class DeclarationAnswers:
    declared_at: datetime.date | None
    self_insured: bool | None
    pensioner: bool | None


@dataclass(frozen=True)
class MonthAnswers:
    period_month: datetime.date
    insured_on_other_ground: bool | None
    other_income_known: bool | None      # False = the trainer said "unknown"; None = not answered
    other_insurable_income: Decimal | None


@dataclass(frozen=True)
class Blocker:
    code: str
    month: datetime.date | None = None


def confirm_blockers(answers: DeclarationAnswers, months: list[MonthAnswers]) -> list[Blocker]:
    """What still has to be answered before the declaration can be confirmed (empty = ready)."""
    blockers = []
    if answers.declared_at is None:
        blockers.append(Blocker('DECLARED_AT_MISSING'))
    if answers.self_insured is None:
        blockers.append(Blocker('SELF_INSURED_MISSING'))
    if answers.pensioner is None:
        blockers.append(Blocker('PENSIONER_MISSING'))
    for month in months:
        if month.insured_on_other_ground is None:
            blockers.append(Blocker('MONTH_INSURED_MISSING', month.period_month))
        elif month.insured_on_other_ground and (
            month.other_income_known is None
            or (month.other_income_known and month.other_insurable_income is None)
        ):
            blockers.append(Blocker('MONTH_INCOME_MISSING', month.period_month))
    return blockers


def declaration_actions(*, assignment_status: str, latest_status: str | None, ready: bool,
                        permission_codes: set[str]) -> list[str]:
    """What the UI may offer for the assignment's declaration (spec 12 §2.1).

    create_declaration: the first one, or a new version after a confirmed one.
    update_declaration / confirm_declaration: on the current draft (confirm only when nothing is missing).
    """
    if assignment_status not in OPEN_STATUSES:
        return []
    actions = []
    can_write = Perm.ASSIGNMENT_WRITE in permission_codes
    if can_write and latest_status in (None, DeclarationStatus.CONFIRMED):
        actions.append('create_declaration')
    if latest_status == DeclarationStatus.DRAFT:
        if can_write:
            actions.append('update_declaration')
        if ready and Perm.COMPLIANCE_WRITE in permission_codes:
            actions.append('confirm_declaration')
    return actions
