"""Payment state of an enrollment (spec 04 §3.2, §11.1). Pure functions.

MVP rules (decided 2026-10-11):
- An installment is paid in full or not at all (no partial payments); one
  confirmation can cover several installments ("paid for X months").
- A payment counts once a person confirms it; a reversal undoes it.
- Overdue: unpaid and the due date is before today (company's calendar day).
"""
import datetime
from dataclasses import dataclass, field
from decimal import Decimal

from participants.domain.choices import AllocationKind

ZERO = Decimal('0.00')


class InstallmentState:
    PAID = 'PAID'
    DUE = 'DUE'            # not paid, not yet late
    OVERDUE = 'OVERDUE'    # not paid, due date passed


class PaymentStatus:
    UNPAID = 'UNPAID'
    PARTIAL = 'PARTIAL'
    PAID = 'PAID'


@dataclass(frozen=True)
class InstallmentRow:
    id: object
    sequence_no: int
    due_date: datetime.date
    amount: Decimal


@dataclass(frozen=True)
class AllocationRow:
    id: object
    installment_id: object
    kind: str
    amount: Decimal
    received_on: datetime.date
    reverses_id: object = None


@dataclass(frozen=True)
class InstallmentStatus:
    installment: InstallmentRow
    state: str
    paid_on: datetime.date | None = None
    allocation_id: object = None  # the payment to reverse, when paid


@dataclass(frozen=True)
class EnrollmentPayments:
    installments: list = field(default_factory=list)
    paid: Decimal = ZERO
    outstanding: Decimal = ZERO
    overdue: Decimal = ZERO
    status: str = PaymentStatus.UNPAID

    @property
    def is_overdue(self):
        return self.overdue > 0

    @property
    def fully_paid(self):
        return self.outstanding == 0


def payment_state(installments, allocations, today, agreed_price):
    reversed_ids = {a.reverses_id for a in allocations if a.kind == AllocationKind.REVERSAL}
    active = {
        a.installment_id: a for a in allocations
        if a.kind == AllocationKind.INSTALLMENT and a.id not in reversed_ids
    }

    statuses = []
    for inst in sorted(installments, key=lambda i: i.sequence_no):
        payment = active.get(inst.id)
        if payment is not None:
            statuses.append(InstallmentStatus(inst, InstallmentState.PAID, payment.received_on, payment.id))
        elif inst.due_date < today:
            statuses.append(InstallmentStatus(inst, InstallmentState.OVERDUE))
        else:
            statuses.append(InstallmentStatus(inst, InstallmentState.DUE))

    paid = sum((s.installment.amount for s in statuses if s.state == InstallmentState.PAID), ZERO)
    overdue = sum((s.installment.amount for s in statuses if s.state == InstallmentState.OVERDUE), ZERO)
    total = agreed_price or ZERO
    outstanding = max(total - paid, ZERO)
    status = (PaymentStatus.PAID if total > 0 and outstanding == 0
              else PaymentStatus.PARTIAL if paid > 0 else PaymentStatus.UNPAID)
    return EnrollmentPayments(statuses, paid, outstanding, overdue, status)


def received_total(allocations) -> Decimal:
    """Money actually received: confirmed payments minus their reversals (ADR-0002 fee basis)."""
    total = ZERO
    for a in allocations:
        total += -a.amount if a.kind == AllocationKind.REVERSAL else a.amount
    return total


def close_blockers(enrollment_status, payments):
    """What still prevents closing (spec 04 §11.2, MVP subset)."""
    blockers = []
    if enrollment_status != 'ACTIVE':
        blockers.append('NOT_ACTIVE')
    if not payments.fully_paid:
        blockers.append('OUTSTANDING_BALANCE')
    return blockers
