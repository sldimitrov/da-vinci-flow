"""Marking a month's fees as reported to NAP, after D1 / D6 are filed (UC-B9, ADR-0004)."""
import datetime

from django.db import transaction

from core.models import User
from trainers.domain.choices import AssignmentStatus
from trainers.selectors.compliance_export import compliance_report_assignment_ids
from trainers.services.assignments import assignment_mark_reported


@transaction.atomic
def compliance_month_mark_reported(*, user: User, month: datetime.date) -> int:
    """Every PAID fee in the month's D1 / D6 becomes REPORTED; fees not yet paid are left. Returns how many."""
    ids = compliance_report_assignment_ids(user=user, month=month, statuses={AssignmentStatus.PAID})
    for assignment_id in ids:
        assignment_mark_reported(user=user, assignment_id=assignment_id)
    return len(ids)
