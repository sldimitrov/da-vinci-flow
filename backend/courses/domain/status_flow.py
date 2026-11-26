"""Course status flow (decided 2026-10-09, added to spec 02 and spec 08).

    DRAFT ──open──▶ OPEN ──start──▶ ACTIVE ──complete──▶ COMPLETED ──archive──▶ ARCHIVED
      │               │                                                   ▲
      └────cancel─────┴──▶ CANCELLED (reason required) ──────archive──────┘

- Forward only; no going back (mistakes are handled by cancelling).
- Manual: dates are shown but don't block a transition.
- Only DRAFT and OPEN courses can be cancelled.

Pure rules, no database access, so they're easy to read and test.
"""
from dataclasses import dataclass

from django.db import models

from core.rbac import Perm


class CourseStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    OPEN = 'OPEN', 'Open'
    ACTIVE = 'ACTIVE', 'Active'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'
    ARCHIVED = 'ARCHIVED', 'Archived'


@dataclass(frozen=True)
class Transition:
    action: str
    from_statuses: frozenset
    to_status: str
    permission: str
    audit_action: str
    requires_reason: bool = False


TRANSITIONS = {
    t.action: t
    for t in [
        Transition('open', frozenset({CourseStatus.DRAFT}), CourseStatus.OPEN, Perm.COURSE_WRITE, 'COURSE_OPENED'),
        Transition('start', frozenset({CourseStatus.OPEN}), CourseStatus.ACTIVE, Perm.COURSE_WRITE, 'COURSE_STARTED'),
        Transition('complete', frozenset({CourseStatus.ACTIVE}), CourseStatus.COMPLETED, Perm.COURSE_WRITE,
                   'COURSE_COMPLETED'),
        Transition('cancel', frozenset({CourseStatus.DRAFT, CourseStatus.OPEN}), CourseStatus.CANCELLED,
                   Perm.COURSE_WRITE, 'COURSE_CANCELLED', requires_reason=True),
        Transition('archive', frozenset({CourseStatus.COMPLETED, CourseStatus.CANCELLED}), CourseStatus.ARCHIVED,
                   Perm.COURSE_ARCHIVE, 'COURSE_ARCHIVED'),
    ]
}


def allowed_actions(status, permission_codes):
    """Actions possible from this status for a user with these permissions (spec 12 §2.1)."""
    return [
        action for action, t in TRANSITIONS.items()
        if status in t.from_statuses and t.permission in permission_codes
    ]
