"""Home dashboard action queues (spec 12 §7.1).

Counts of work that needs a person, each a drill-down into a list. Read-only;
the numbers come from the owning apps' selectors, so the rules (what is
"overdue", when an assignment can be activated) live in one place. A block is
None when the user may not read that area.
"""
import datetime
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from core.models import User
from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from courses.domain.status_flow import CourseStatus
from courses.selectors.courses import list_courses
from participants.domain.choices import EnrollmentStatus
from participants.selectors.enrollments import get_payments, list_enrollments
from shared.domain.dates import business_today
from trainers.domain.choices import AssignmentStatus
from trainers.selectors.assignments import assignment_list


@dataclass(frozen=True)
class Money:
    currency: str
    amount: Decimal


@dataclass(frozen=True)
class EnrollmentQueues:
    overdue_count: int
    overdue_amounts: list[Money]   # one per currency
    draft_count: int                # still missing a price, a plan or activation
    active_count: int


@dataclass(frozen=True)
class AssignmentQueues:
    contract_to_sign_count: int     # CONTRACT_READY
    to_activate_count: int          # CONTRACTED and the service period has started
    to_complete_count: int          # ACTIVE and the service period has ended
    active_count: int


@dataclass(frozen=True)
class CourseQueues:
    open_count: int
    active_count: int


@dataclass(frozen=True)
class ActionQueues:
    as_of: datetime.date
    enrollments: EnrollmentQueues | None
    assignments: AssignmentQueues | None
    courses: CourseQueues | None


def action_queues_get(*, user: User, today: datetime.date | None = None) -> ActionQueues:
    today = today or business_today()
    codes = get_permission_codes(user)
    return ActionQueues(
        as_of=today,
        enrollments=_enrollment_queues(user, today) if Perm.PARTICIPANT_READ in codes else None,
        assignments=_assignment_queues(user, today) if Perm.TRAINER_READ in codes else None,
        courses=_course_queues(user) if Perm.COURSE_READ in codes else None,
    )


def _enrollment_queues(user: User, today: datetime.date) -> EnrollmentQueues:
    overdue = defaultdict(Decimal)
    overdue_count = 0
    active = list_enrollments(user, status=EnrollmentStatus.ACTIVE)
    for enrollment in active:
        payments = get_payments(enrollment, today)
        if payments.is_overdue:
            overdue_count += 1
            overdue[enrollment.currency] += payments.overdue
    return EnrollmentQueues(
        overdue_count=overdue_count,
        overdue_amounts=[Money(currency, amount) for currency, amount in sorted(overdue.items())],
        draft_count=list_enrollments(user, status=EnrollmentStatus.DRAFT).count(),
        active_count=len(active),
    )


def _assignment_queues(user: User, today: datetime.date) -> AssignmentQueues:
    def of(status):
        return assignment_list(user=user, filters={'status': status})

    return AssignmentQueues(
        contract_to_sign_count=of(AssignmentStatus.CONTRACT_READY).count(),
        to_activate_count=of(AssignmentStatus.CONTRACTED).filter(service_start_date__lte=today).count(),
        to_complete_count=of(AssignmentStatus.ACTIVE).filter(service_end_date__lt=today).count(),
        active_count=of(AssignmentStatus.ACTIVE).count(),
    )


def _course_queues(user: User) -> CourseQueues:
    return CourseQueues(
        open_count=list_courses(user, status=CourseStatus.OPEN).count(),
        active_count=list_courses(user, status=CourseStatus.ACTIVE).count(),
    )
