"""The trainer's gross fee (ADR-0002, UC-B7). Pure: no ORM.

suggested gross = revenue received for the course × trainers' part (company setting) × the
assignment's share. The net amount (expenses, insurance, tax) needs the versioned legal rule set
(spec 11) and is not calculated here.
"""
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal('0.01')
HUNDRED = Decimal('100')
# The fee is a business share, not a legal component, so it is rounded once, to the cent.
ROUNDING = 'HALF_UP to 0.01'


def suggested_gross(*, revenue_received: Decimal, fee_percent: Decimal, share_percent: Decimal) -> Decimal:
    raw = revenue_received * fee_percent / HUNDRED * share_percent / HUNDRED
    return raw.quantize(CENT, rounding=ROUND_HALF_UP)


def override_errors(*, gross_override: Decimal | None, override_reason: str | None) -> list[str]:
    """A different amount than suggested needs a reason (UC-B7)."""
    if gross_override is None:
        return []
    if gross_override < 0:
        return ['GROSS_NEGATIVE']
    if not (override_reason or '').strip():
        return ['OVERRIDE_REASON_REQUIRED']
    return []
