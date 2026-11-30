"""Proposing a monthly installment schedule (spec 04 §7.2, decided 2026-10-11).

One installment per calendar month of the course, the first due on the start
date and then on the same day each month; equal amounts, with the last one
absorbing the rounding difference. The admin can change every amount and date
before the enrollment is activated. Pure functions: no database access.
"""
import calendar
import datetime
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal

CENT = Decimal('0.01')


@dataclass(frozen=True)
class ProposedInstallment:
    sequence_no: int
    due_date: datetime.date
    amount: Decimal


def months_spanned(start, end):
    """Calendar months touched by the period, e.g. 02.11 – 26.02 → 4 (Nov, Dec, Jan, Feb)."""
    return (end.year - start.year) * 12 + end.month - start.month + 1


def add_months(date, months):
    """Same day of the month, months later; clamped to the month's last day (31.01 + 1 → 28/29.02)."""
    month_index = date.month - 1 + months
    year, month = date.year + month_index // 12, month_index % 12 + 1
    return date.replace(year=year, month=month, day=min(date.day, calendar.monthrange(year, month)[1]))


def split_equally(total, count):
    """Equal parts rounded down to the cent; the last part takes the remainder.

    316.00 / 3 → 105.33, 105.33, 105.34. The parts always add up to the total.
    """
    if count < 1:
        raise ValueError('count must be at least 1')
    base = (total / count).quantize(CENT, rounding=ROUND_DOWN)
    return [base] * (count - 1) + [total - base * (count - 1)]


def propose_monthly_schedule(total, course_start, course_end):
    count = months_spanned(course_start, course_end)
    return [
        ProposedInstallment(sequence_no=i + 1, due_date=add_months(course_start, i), amount=amount)
        for i, amount in enumerate(split_equally(total, count))
    ]


def is_equal_split(amounts):
    """True when the amounts are what split_equally would produce (plan type FIXED vs CUSTOM)."""
    return list(amounts) == split_equally(sum(amounts, Decimal('0')), len(amounts))
