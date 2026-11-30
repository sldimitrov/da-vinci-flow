"""Human-readable codes like CRS-2026-0001 (spec 02, spec 07 §4.6)."""
from django.db import connection
from django.utils import timezone

# A single UPSERT both creates the counter on first use and increments it,
# so two requests at the same time can never get the same number.
_NEXT_VALUE_SQL = """
    INSERT INTO business_counters (company_id, counter_key, next_value, updated_at)
    VALUES (%s, %s, 2, now())
    ON CONFLICT (company_id, counter_key)
    DO UPDATE SET next_value = business_counters.next_value + 1, updated_at = now()
    RETURNING next_value - 1
"""


def next_number(company, counter_key):
    """Allocate the next number (1, 2, 3, ...) for this company and counter."""
    with connection.cursor() as cursor:
        cursor.execute(_NEXT_VALUE_SQL, [company.pk, counter_key])
        return cursor.fetchone()[0]


def next_code(company, prefix, *, year=None):
    """E.g. next_code(company, 'CRS') → 'CRS-2026-0001'. Numbering restarts each year."""
    year = year or timezone.localdate().year
    number = next_number(company, f'{prefix}:{year}')
    return f'{prefix}-{year}-{number:04d}'
