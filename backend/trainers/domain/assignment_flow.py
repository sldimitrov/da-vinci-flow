"""TrainerAssignment state machine (spec 03 §3.2). Pure: no ORM, no request.

Proof of concept: the commands reach DRAFT → CONTRACT_READY → CONTRACTED →
ACTIVE → COMPLETED, plus CANCELLED. Acceptance, calculation, payout and
reporting add their transitions when those features are built.
"""
import datetime
from dataclasses import dataclass

from core.rbac import Perm
from trainers.domain.choices import AssignmentStatus as S


@dataclass(frozen=True)
class Transition:
    action: str
    from_statuses: frozenset[str]
    to_status: str
    permission: str


TRANSITIONS = {
    t.action: t
    for t in [
        # Creating or editing the draft contract (re-entrant until it is signed).
        Transition('prepare_contract', frozenset({S.DRAFT, S.CONTRACT_READY}), S.CONTRACT_READY, Perm.ASSIGNMENT_WRITE),
        Transition('sign_contract', frozenset({S.CONTRACT_READY}), S.CONTRACTED, Perm.CONTRACT_APPROVE),
        Transition('activate', frozenset({S.CONTRACTED}), S.ACTIVE, Perm.ASSIGNMENT_WRITE),
        Transition('complete', frozenset({S.ACTIVE}), S.COMPLETED, Perm.ASSIGNMENT_WRITE),
        # Only before the service has started (spec 03 §7.3).
        Transition('cancel', frozenset({S.DRAFT, S.CONTRACT_READY, S.CONTRACTED}), S.CANCELLED, Perm.ASSIGNMENT_WRITE),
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


def action_blockers(action: str, facts: AssignmentFacts) -> list[str]:
    """Why an action that the status allows can't run yet (empty = it can)."""
    if action == 'activate' and facts.today < facts.service_start_date:
        return ['SERVICE_NOT_STARTED']
    return []


def allowed_actions(facts: AssignmentFacts, permission_codes: set[str]) -> list[str]:
    """Actions the UI may offer now (spec 12 §2.1)."""
    return [
        action for action, t in TRANSITIONS.items()
        if facts.status in t.from_statuses and t.permission in permission_codes
        and not action_blockers(action, facts)
    ]


def blockers(facts: AssignmentFacts) -> list[str]:
    """Blockers of the actions the current status offers, for the UI to explain."""
    return sorted({
        code for action, t in TRANSITIONS.items() if facts.status in t.from_statuses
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
