"""The trainers list as spreadsheet rows (export of the filtered list, decided 2026-10-29).

ЕГН / ЛНЧ and IBAN are masked exactly as on screen (spec 09: RESTRICTED); full values only ever
appear on generated documents.
"""
from django.db.models import QuerySet

from documents.services.spreadsheet import Column
from shared.domain.dates import business_date
from trainers.domain.identity import mask_iban, mask_personal_id
from trainers.models import Trainer

STATUS_LABELS = {'ACTIVE': 'Активен', 'INACTIVE': 'Неактивен', 'ARCHIVED': 'Архивиран'}
ID_TYPE_LABELS = {'EGN': 'ЕГН', 'LNCH': 'ЛНЧ'}

COLUMNS = [
    Column('Код'), Column('Име'), Column('Статус'), Column('Имейл'), Column('Телефон'),
    Column('Документ'), Column('ЕГН / ЛНЧ (маскиран)'), Column('IBAN (маскиран)'),
    Column('Създаден', number_format='DD.MM.YYYY'),
]


def trainer_export_rows(*, trainers: QuerySet[Trainer]) -> list[list]:
    return [
        [t.code, t.full_name, STATUS_LABELS.get(t.status, t.status), t.email, t.phone,
         ID_TYPE_LABELS.get(t.personal_id_type or '', None), mask_personal_id(t.personal_id),
         mask_iban(t.payout_iban), business_date(t.created_at)]
        for t in trainers
    ]
