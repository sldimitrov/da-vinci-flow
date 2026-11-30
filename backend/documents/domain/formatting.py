"""bg-BG formatting for documents (spec 10 §11.1: locale centralised, Decimal money, never floats)."""
import datetime
from decimal import ROUND_HALF_UP, Decimal

BLANK_DATE = '__.__.20__'  # what the paper form shows when the date isn't known yet
BLANK_LINE = '_' * 26      # a blank to fill in by hand, when the system doesn't hold the value


def document_date(value: datetime.date | None) -> str:
    """2026-11-02 → "02.11.2026"; no date → the form's blank."""
    return value.strftime('%d.%m.%Y') if value else BLANK_DATE


def document_money(amount: Decimal) -> str:
    """Decimal("1200") → "1 200,00" (space thousands separator, comma decimals)."""
    quantized = amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    sign = '-' if quantized < 0 else ''
    whole, cents = f'{abs(quantized):.2f}'.split('.')
    groups = []
    while whole:
        groups.insert(0, whole[-3:])
        whole = whole[:-3]
    return f'{sign}{" ".join(groups)},{cents}'
