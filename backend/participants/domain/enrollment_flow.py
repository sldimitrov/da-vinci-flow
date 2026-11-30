"""Enrollment flow.

DRAFT: price and payment plan can be set and changed any number of times.
activate: DRAFT → ACTIVE once the prerequisites hold; the plan is then fixed.
Cancellation and closing come with payments (later).
"""
from decimal import Decimal

from participants.domain.choices import EnrollmentStatus

# Courses that accept enrollments.
ENROLLABLE_COURSE_STATUSES = frozenset({'OPEN', 'ACTIVE'})


def activation_blockers(*, enrollment_status, course_status, participant_status, agreed_price, plan_total,
                        installment_amounts):
    """What still prevents activation, as stable codes (empty list = can activate)."""
    blockers = []
    if enrollment_status != EnrollmentStatus.DRAFT:
        blockers.append('NOT_DRAFT')
    if course_status not in ENROLLABLE_COURSE_STATUSES:
        blockers.append('COURSE_NOT_OPEN')
    if participant_status != 'ACTIVE':
        blockers.append('PARTICIPANT_NOT_ACTIVE')
    if agreed_price is None:
        blockers.append('PRICE_MISSING')
    if not installment_amounts:
        blockers.append('PAYMENT_PLAN_MISSING')
    elif agreed_price is not None and (
        plan_total != agreed_price or sum(installment_amounts, Decimal('0')) != agreed_price
    ):
        blockers.append('PLAN_TOTAL_MISMATCH')
    return blockers
