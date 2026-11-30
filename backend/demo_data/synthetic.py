"""Synthetic personal numbers and IBANs for tests and the demo (never real people's data).

They pass the real checksums, so the validators accept them, but they are made up: the ЕГН
birth dates and region digits are generated from a counter, and every IBAN uses the bank
code "TEST", which no Bulgarian bank has.
"""
import datetime

_EGN_WEIGHTS = (2, 4, 8, 5, 10, 9, 7, 3, 6)


def synthetic_egn(n: int) -> str:
    """The n-th synthetic ЕГН: born 1980-01-01 + n days, region digits from n, valid checksum."""
    birth = datetime.date(1980, 1, 1) + datetime.timedelta(days=n)
    prefix = f'{birth:%y}{birth.month:02d}{birth.day:02d}{n % 1000:03d}'
    check = sum(int(d) * w for d, w in zip(prefix, _EGN_WEIGHTS)) % 11
    return prefix + str(0 if check == 10 else check)


def synthetic_iban(n: int) -> str:
    """The n-th synthetic Bulgarian IBAN with valid check digits and the fake bank code TEST."""
    bban = f'TEST9661{10 + n % 90:02d}{n:08d}'[-18:]
    numeric = ''.join(str(int(c, 36)) for c in bban + 'BG00')
    return f'BG{98 - int(numeric) % 97:02d}{bban}'
