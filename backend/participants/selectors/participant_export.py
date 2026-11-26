"""The participants list as spreadsheet rows (export of the filtered list, decided 2026-10-29)."""
from django.db.models import QuerySet

from documents.services.spreadsheet import Column
from participants.models import Participant
from shared.domain.dates import business_date

STATUS_LABELS = {'ACTIVE': 'Активен', 'ARCHIVED': 'Архивиран'}

COLUMNS = [
    Column('Код'), Column('Име'), Column('Фамилия'), Column('Имейл'), Column('Телефон'), Column('Статус'),
    Column('Създаден', number_format='DD.MM.YYYY'),
]


def participant_export_rows(*, participants: QuerySet[Participant]) -> list[list]:
    return [
        [p.code, p.first_name, p.last_name, p.email, p.phone, STATUS_LABELS.get(p.status, p.status),
         business_date(p.created_at)]
        for p in participants
    ]
