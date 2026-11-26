"""TrainerAssignment state machine (spec 03 §3.2 as changed by ADR-0002). Pure: no ORM, no request.

Order: DRAFT → ACTIVE → COMPLETED → ACCEPTED → CALCULATED → CONTRACT_READY → CONTRACTED → PAID → REPORTED.
The fee is calculated, and the contract prepared, after the course ends. Cancelling is only
possible before the course runs. Paid and reported are marked by hand (ADR-0004); READY_FOR_PAYMENT
is not used.
"""
import datetime
from dataclasses import dataclass
from decimal import Decimal

from core.rbac import Perm
from trainers.domain.choices import AcceptanceStatus, CalculationStatus
from trainers.domain.choices import AssignmentStatus as S

FULL_SHARE = Decimal('100')


@dataclass(frozen=True)
class Transition:
    action: str
    from_statuses: frozenset[str]
    to_status: str | None  # None: the action works inside the status (drafts, settings)
    permission: str


TRANSITIONS = {
    t.action: t
    for t in [
        Transition('activate', frozenset({S.DRAFT}), S.ACTIVE, Perm.ASSIGNMENT_WRITE),
        Transition('complete', frozenset({S.ACTIVE}), S.COMPLETED, Perm.ASSIGNMENT_WRITE),
        # The trainer's share of the trainers' part of the revenue; fixed once the fee is approved.
        Transition('update_fee_share', frozenset({S.DRAFT, S.ACTIVE, S.COMPLETED, S.ACCEPTED}), None,
                   Perm.ASSIGNMENT_WRITE),
        Transition('start_acceptance', frozenset({S.COMPLETED}), None, Perm.ASSIGNMENT_WRITE),
        # A rejected acceptance leaves the assignment COMPLETED (UC-B6).
        Transition('finalize_acceptance', frozenset({S.COMPLETED}), S.ACCEPTED, Perm.ASSIGNMENT_WRITE),
        # A new draft calculation replaces the previous draft (revenue read again).
        Transition('calculate', frozenset({S.ACCEPTED}), None, Perm.CALCULATION_RUN),
        Transition('approve_calculation', frozenset({S.ACCEPTED}), S.CALCULATED, Perm.CALCULATION_APPROVE),
        # Creating or editing the draft contract (re-entrant until it is signed).
        Transition('prepare_contract', frozenset({S.CALCULATED, S.CONTRACT_READY}), S.CONTRACT_READY,
                   Perm.ASSIGNMENT_WRITE),
        Transition('sign_contract', frozenset({S.CONTRACT_READY}), S.CONTRACTED, Perm.CONTRACT_APPROVE),
        # Paid outside the system, marked by hand (ADR-0004: no payout object, no bank reconciliation).
        Transition('mark_paid', frozenset({S.CONTRACTED}), S.PAID, Perm.PAYOUT_CONFIRM),
        # A wrongly marked payment is undone with a reason; the audit trail keeps both.
        Transition('undo_payment', frozenset({S.PAID}), S.CONTRACTED, Perm.PAYOUT_CONFIRM),
        # D1 / D6 filed outside the system (UC-B9).
        Transition('mark_reported', frozenset({S.PAID}), S.REPORTED, Perm.COMPLIANCE_WRITE),
        # Only before the course runs (ADR-0002).
        Transition('cancel', frozenset({S.DRAFT}), S.CANCELLED, Perm.ASSIGNMENT_WRITE),
    ]
}

# Statuses that still occupy the trainer + course pair (no second assignment for the same pair).
LIVE_STATUSES = frozenset(S.values) - {S.CANCELLED}


@dataclass(frozen=True)
class AssignmentFacts:
    """What the rules need to know about one assignment."""

    status: str
    service_start_date: datetime.date
    today: datetime.date
    acceptance_status: str | None = None     # latest acceptance version
    calculation_status: str | None = None    # latest fee calculation version
    declaration_confirmed: bool = False
    course_shares_total: Decimal = FULL_SHARE  # fee shares of all live assignments on the course


def _applies(action: str, facts: AssignmentFacts) -> bool:
    """Whether the action makes sense now at all (a draft to finish, nothing to start twice)."""
    if action == 'start_acceptance':
        return facts.acceptance_status != AcceptanceStatus.DRAFT
    if action == 'finalize_acceptance':
        return facts.acceptance_status == AcceptanceStatus.DRAFT
    if action == 'approve_calculation':
        return facts.calculation_status == CalculationStatus.DRAFT
    return True


def action_blockers(action: str, facts: AssignmentFacts) -> list[str]:
    """Why an action that the status allows can't run yet (empty = it can)."""
    if action == 'activate' and facts.today < facts.service_start_date:
        return ['SERVICE_NOT_STARTED']
    if action in ('calculate', 'approve_calculation'):
        found = []
        if not facts.declaration_confirmed:
            found.append('DECLARATION_NOT_CONFIRMED')
        if facts.course_shares_total != FULL_SHARE:
            found.append('FEE_SHARES_NOT_100')
        return found
    return []


def allowed_actions(facts: AssignmentFacts, permission_codes: set[str]) -> list[str]:
    """Actions the UI may offer now (spec 12 §2.1)."""
    return [
        action for action, t in TRANSITIONS.items()
        if facts.status in t.from_statuses and t.permission in permission_codes
        and _applies(action, facts) and not action_blockers(action, facts)
    ]


def blockers(facts: AssignmentFacts) -> list[str]:
    """Blockers of the actions the current status offers, for the UI to explain."""
    return sorted({
        code for action, t in TRANSITIONS.items() if facts.status in t.from_statuses and _applies(action, facts)
        for code in action_blockers(action, facts)
    })


def period_errors(*, course_start: datetime.date, course_end: datetime.date,
                  start: datetime.date, end: datetime.date) -> list[str]:
    """The service period must be a valid range inside the course dates."""
    if end < start:
        return ['PERIOD_END_BEFORE_START']
    if start < course_start or end > course_end:
        return ['PERIOD_OUTSIDE_COURSE']
    return []
