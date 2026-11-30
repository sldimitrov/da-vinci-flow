"""A trainer's personal number (ЕГН / ЛНЧ) and payout IBAN: validation and masking. Pure: no ORM.

Both are RESTRICTED data (spec 09 §6): shown masked everywhere, never written to logs or
the audit trail, and printed in full only on generated documents.
"""
import datetime
import re

from django.db import models


class PersonalIdType(models.TextChoices):
    EGN = 'EGN', 'ЕГН'      # Bulgarian citizens
    LNCH = 'LNCH', 'ЛНЧ'    # foreigners with a Bulgarian personal number


_EGN_WEIGHTS = (2, 4, 8, 5, 10, 9, 7, 3, 6)
_LNCH_WEIGHTS = (21, 19, 17, 13, 11, 9, 7, 3, 1)
# Length of a valid IBAN per country; Bulgaria is all we need now.
_IBAN_LENGTHS = {'BG': 22}


def normalize(value: str) -> str:
    """Remove spaces and dashes, upper-case: what we store and validate."""
    return re.sub(r'[\s-]', '', value or '').upper()


def personal_id_error(id_type: str, value: str) -> str | None:
    """None if valid, otherwise a short code: INVALID_FORMAT, INVALID_DATE or INVALID_CHECKSUM."""
    if not re.fullmatch(r'\d{10}', value):
        return 'INVALID_FORMAT'
    digits = [int(c) for c in value]
    if id_type == PersonalIdType.LNCH:
        return None if sum(d * w for d, w in zip(digits, _LNCH_WEIGHTS)) % 10 == digits[9] else 'INVALID_CHECKSUM'
    if egn_birth_date(value) is None:
        return 'INVALID_DATE'
    check = sum(d * w for d, w in zip(digits, _EGN_WEIGHTS)) % 11
    return None if (0 if check == 10 else check) == digits[9] else 'INVALID_CHECKSUM'


def egn_birth_date(egn: str) -> datetime.date | None:
    """The birth date encoded in an ЕГН (months +20 for 1800s, +40 for 2000s), or None if impossible."""
    year, month, day = int(egn[0:2]), int(egn[2:4]), int(egn[4:6])
    if month > 40:
        year, month = 2000 + year, month - 40
    elif month > 20:
        year, month = 1800 + year, month - 20
    else:
        year += 1900
    try:
        return datetime.date(year, month, day)
    except ValueError:
        return None


def iban_error(value: str) -> str | None:
    """None if valid (format + mod-97 check digits), otherwise INVALID_FORMAT or INVALID_CHECKSUM."""
    if not re.fullmatch(r'[A-Z]{2}\d{2}[A-Z0-9]{10,30}', value):
        return 'INVALID_FORMAT'
    expected_length = _IBAN_LENGTHS.get(value[:2])
    if expected_length is not None and len(value) != expected_length:
        return 'INVALID_FORMAT'
    if value[:2] == 'BG' and not re.fullmatch(r'BG\d{2}[A-Z]{4}\d{6}[A-Z0-9]{8}', value):
        return 'INVALID_FORMAT'
    rearranged = value[4:] + value[:4]
    number = ''.join(str(int(c, 36)) for c in rearranged)
    return None if int(number) % 97 == 1 else 'INVALID_CHECKSUM'


def mask_personal_id(value: str | None) -> str | None:
    """"8001010007" → "******0007" (spec 09 §6)."""
    return f'******{value[-4:]}' if value else None


def mask_iban(value: str | None) -> str | None:
    """"BG80BNBG96611020345678" → "BG** **** **** 5678" (spec 09 §6)."""
    return f'{value[:2]}** **** **** {value[-4:]}' if value else None


def group_iban(value: str) -> str:
    """"BG80BNBG96611020345678" → "BG80 BNBG 9661 1020 3456 78" (how an IBAN is printed)."""
    return ' '.join(value[i:i + 4] for i in range(0, len(value), 4))
