"""The private setup file: parsing and validation. Pure: no ORM, no request.

A JSON file that is never in Git (`/private/` locally, the data folder on the server):

    {
      "company": {"legal_name": "", "eik": "", "registered_address": "", "default_currency": "EUR",
                  "representative_name": "", "representative_title": "", "signing_place": "",
                  "notification_email": ""},
      "course_dates": {"start": "2027-01-04", "end": "2027-06-30"},
      "users": [{"full_name": "", "email": ""}],
      "trainers": [{"first_name": "", "middle_name": "", "last_name": "", "email": "", "phone": "",
                    "address": "", "personal_id_type": "EGN", "personal_id": "", "payout_iban": "",
                    "courses": ["01-PYTHON"]}]
    }

A trainer's personal number and IBAN may both be left out and filled in later in the app.
Problems name the record by position and never repeat a value, so the output is safe to share.
"""
import datetime
import json
from dataclasses import dataclass

from trainers.domain.identity import PersonalIdType, iban_error, normalize, personal_id_error

COMPANY_REQUIRED = ('legal_name', 'eik', 'registered_address', 'default_currency')
COMPANY_OPTIONAL = ('representative_name', 'representative_title', 'signing_place', 'notification_email')
IDENTITY = ('personal_id_type', 'personal_id', 'payout_iban')
TRAINER_TEXT = ('first_name', 'middle_name', 'last_name', 'email', 'phone', 'address', *IDENTITY)
SECTIONS = ('company', 'course_dates', 'users', 'trainers')


class SetupFileError(Exception):
    def __init__(self, problems: list[str]):
        super().__init__('\n'.join(problems))
        self.problems = problems


@dataclass(frozen=True)
class TrainerEntry:
    fields: dict[str, str]
    courses: tuple[str, ...]

    @property
    def has_identity(self) -> bool:
        return all(self.fields[name] for name in IDENTITY)


@dataclass(frozen=True)
class AcademySetup:
    company: dict[str, str]
    course_start: datetime.date
    course_end: datetime.date
    users: tuple[dict[str, str], ...]
    trainers: tuple[TrainerEntry, ...]


def setup_file_parse(content: bytes, *, course_codes: set[str]) -> AcademySetup:
    """The validated setup, or SetupFileError with every problem found."""
    try:
        data = json.loads(content.decode('utf-8-sig'))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        where = f' (line {exc.lineno})' if isinstance(exc, json.JSONDecodeError) else ''
        raise SetupFileError([f'The file is not valid UTF-8 JSON{where}.']) from exc
    if not isinstance(data, dict):
        raise SetupFileError(['The file must contain one JSON object.'])

    problems: list[str] = []
    _unknown_keys(data, SECTIONS, 'file', problems)
    company = _record(data.get('company'), (*COMPANY_REQUIRED, *COMPANY_OPTIONAL), COMPANY_REQUIRED, 'company', problems)
    if company['default_currency'] and company['default_currency'].upper() != 'EUR':
        problems.append('company.default_currency: must be EUR, like the course prices.')
    start, end = _dates(data.get('course_dates'), problems)
    users = [_record(item, ('full_name', 'email'), ('full_name', 'email'), f'users[{n}]', problems)
             for n, item in enumerate(_list(data, 'users', problems), start=1)]
    if not users:
        problems.append('users: at least one user is needed.')
    _duplicates([u['email'].lower() for u in users], 'users: the same email', problems)
    trainers = [_trainer(item, f'trainers[{n}]', course_codes, problems)
                for n, item in enumerate(_list(data, 'trainers', problems), start=1)]
    _duplicates([normalize(t.fields['personal_id']) for t in trainers], 'trainers: the same personal number', problems)
    # Two trainers on one course need fee shares that add up to 100%: that is decided in the app.
    _duplicates([code for t in trainers for code in t.courses], 'trainers: the same course', problems)

    if problems:
        raise SetupFileError(problems)
    return AcademySetup(company=company, course_start=start, course_end=end, users=tuple(users),
                        trainers=tuple(trainers))


def _trainer(item, where: str, course_codes: set[str], problems: list[str]) -> TrainerEntry:
    courses = item.get('courses', []) if isinstance(item, dict) else []
    texts = {k: v for k, v in item.items() if k != 'courses'} if isinstance(item, dict) else item
    fields = _record(texts, TRAINER_TEXT, ('first_name', 'last_name'), where, problems)
    if not isinstance(courses, list) or not all(isinstance(code, str) for code in courses):
        problems.append(f'{where}.courses: must be a list of course IDs.')
        courses = []
    for code in sorted(set(courses) - course_codes):
        problems.append(f'{where}.courses: unknown course ID "{code}".')

    given = [name for name in IDENTITY if fields[name]]
    if given and len(given) < len(IDENTITY):
        missing = ', '.join(name for name in IDENTITY if name not in given)
        problems.append(f'{where}: give the personal number, its type and the IBAN together (missing: {missing}).')
    elif given:
        if fields['personal_id_type'] not in PersonalIdType.values:
            problems.append(f'{where}.personal_id_type: must be one of {", ".join(PersonalIdType.values)}.')
        elif error := personal_id_error(fields['personal_id_type'], normalize(fields['personal_id'])):
            problems.append(f'{where}.personal_id: {error}.')
        if error := iban_error(normalize(fields['payout_iban'])):
            problems.append(f'{where}.payout_iban: {error}.')
        if not fields['address']:
            problems.append(f'{where}.address: is required together with the personal number.')
    return TrainerEntry(fields=fields, courses=tuple(courses))


def _record(item, allowed: tuple, required: tuple, where: str, problems: list[str]) -> dict[str, str]:
    """Trimmed text of every allowed key ('' when left out or null)."""
    if not isinstance(item, dict):
        problems.append(f'{where}: must be an object.')
        return dict.fromkeys(allowed, '')
    _unknown_keys(item, allowed, where, problems)
    result = {}
    for name in allowed:
        value = item.get(name)
        if value is not None and not isinstance(value, str):
            problems.append(f'{where}.{name}: must be text in quotes.')
            value = None
        elif name in required and not (value or '').strip():
            problems.append(f'{where}.{name}: is required.')
        result[name] = (value or '').strip()
    return result


def _dates(item, problems: list[str]) -> tuple[datetime.date, datetime.date]:
    record = _record(item, ('start', 'end'), ('start', 'end'), 'course_dates', problems)
    parsed = []
    for name in ('start', 'end'):
        try:
            parsed.append(datetime.date.fromisoformat(record[name]))
        except ValueError:
            if record[name]:
                problems.append(f'course_dates.{name}: must be a date like 2027-01-04.')
            parsed.append(datetime.date.min)
    start, end = parsed
    if datetime.date.min not in parsed and end < start:
        problems.append('course_dates: the end is before the start.')
    return start, end


def _list(data: dict, name: str, problems: list[str]) -> list:
    value = data.get(name, [])
    if not isinstance(value, list):
        problems.append(f'{name}: must be a list.')
        return []
    return value


def _unknown_keys(item: dict, allowed: tuple, where: str, problems: list[str]) -> None:
    for key in sorted(set(item) - set(allowed)):
        problems.append(f'{where}: unknown field "{key}".')


def _duplicates(values: list[str], what: str, problems: list[str]) -> None:
    filled = [v for v in values if v]
    if len(filled) != len(set(filled)):
        problems.append(f'{what} is used more than once.')
