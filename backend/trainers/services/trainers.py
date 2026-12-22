"""Trainer commands (spec 03 §5.1, spec 08 /trainers)."""
import datetime
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.services.record import record_audit, snapshot
from core.models import User
from core.services.codes import next_code
from shared.domain.errors import DomainError
from shared.services.model_update import model_update
from trainers.domain.identity import iban_error, normalize, personal_id_error
from trainers.models import Trainer
from trainers.selectors.trainers import trainer_missing_identity

# Address, contacts, personal number and IBAN are personal data and stay out of the audit trail.
TRAINER_AUDIT_FIELDS = ['code', 'first_name', 'middle_name', 'last_name', 'status']
# Master data an update may change. Status changes get their own commands.
TRAINER_UPDATE_FIELDS = ['first_name', 'middle_name', 'last_name', 'address', 'email', 'phone',
                         'personal_id_type', 'personal_id', 'payout_iban', 'birth_date']
# Say *why* a personal number is refused: a number can have 10 digits and still be invalid.
PERSONAL_ID_MESSAGES = {
    ('EGN', 'INVALID_FORMAT'): 'ЕГН трябва да е точно 10 цифри.',
    ('EGN', 'INVALID_DATE'): 'Първите 6 цифри на ЕГН не са валидна дата на раждане (ГГММДД; за родени след 2000 г. месецът е +40).',
    ('EGN', 'INVALID_CHECKSUM'): 'Последната (контролна) цифра на ЕГН не съвпада — проверете за грешно въведена цифра.',
    ('LNCH', 'INVALID_FORMAT'): 'ЛНЧ трябва да е точно 10 цифри.',
    ('LNCH', 'INVALID_CHECKSUM'): 'Последната (контролна) цифра на ЛНЧ не съвпада — проверете за грешно въведена цифра.',
}


@transaction.atomic
def trainer_create(
    *,
    user: User,
    first_name: str,
    last_name: str,
    address: str,
    personal_id_type: str,
    personal_id: str,
    payout_iban: str,
    middle_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    birth_date: datetime.date | None = None,
) -> Trainer:
    """A new ACTIVE trainer. The personal number and IBAN are required (decided 2026-10-24); the birth date
    only matters for an ЛНЧ (the fee calculation needs the birth year, ADR-0003)."""
    identity = _valid_identity(user=user, personal_id_type=personal_id_type, personal_id=personal_id,
                               payout_iban=payout_iban)
    trainer = Trainer(
        company=user.company,
        code=next_code(user.company, 'TRN'),
        first_name=first_name.strip(),
        middle_name=_clean(middle_name),
        last_name=last_name.strip(),
        address=address.strip(),
        email=_clean(email),
        phone=_clean(phone),
        birth_date=birth_date,
        created_by=user,
        **identity,
    )
    trainer.full_clean()
    trainer.save()
    record_audit(actor=user, action='TRAINER_CREATED', resource=trainer,
                 after=snapshot(trainer, TRAINER_AUDIT_FIELDS))
    return trainer


@transaction.atomic
def trainer_create_incomplete(
    *,
    user: User,
    first_name: str,
    last_name: str,
    middle_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    address: str | None = None,
) -> Trainer:
    """A trainer whose personal number and IBAN are not known yet. Only for the initial setup
    (`bootstrap_academy`, decided 2026-12-22); the app itself still requires them.

    The trainer page shows what is missing, and no contract can be prepared until it is filled in.
    """
    trainer = Trainer(
        company=user.company, code=next_code(user.company, 'TRN'), first_name=first_name.strip(),
        middle_name=_clean(middle_name), last_name=last_name.strip(), address=(address or '').strip(),
        email=_clean(email), phone=_clean(phone), created_by=user,
    )
    trainer.full_clean(exclude=[] if trainer.address else ['address'])
    trainer.save()
    record_audit(actor=user, action='TRAINER_CREATED', resource=trainer,
                 after=snapshot(trainer, TRAINER_AUDIT_FIELDS),
                 metadata={'missing_fields': trainer_missing_identity(trainer=trainer)})
    return trainer


@transaction.atomic
def trainer_update(*, user: User, trainer_id: UUID, data: dict) -> Trainer:
    """Change master data. Only the fields present in `data` are touched."""
    trainer = Trainer.objects.select_for_update().filter(company=user.company, pk=trainer_id).first()
    if trainer is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)

    before = snapshot(trainer, TRAINER_AUDIT_FIELDS)
    cleaned = {field: _clean(value) for field, value in data.items()
               if field in TRAINER_UPDATE_FIELDS and field != 'birth_date'}
    if 'birth_date' in data:
        cleaned['birth_date'] = data['birth_date']
    identity_given = {key for key in ('personal_id_type', 'personal_id', 'payout_iban') if cleaned.get(key)}
    if identity_given:
        # A changed personal number needs its type, and vice versa; validate against the stored values.
        cleaned.update(_valid_identity(
            user=user, exclude_trainer=trainer,
            personal_id_type=cleaned.get('personal_id_type') or trainer.personal_id_type,
            personal_id=cleaned.get('personal_id') or trainer.personal_id,
            payout_iban=cleaned.get('payout_iban') or trainer.payout_iban,
        ))
    # An empty value never clears the personal number or IBAN: they are required.
    for key in ('personal_id_type', 'personal_id', 'payout_iban'):
        if key in cleaned and not cleaned[key]:
            del cleaned[key]

    trainer, changed = model_update(
        instance=trainer, fields=TRAINER_UPDATE_FIELDS, data=cleaned,
        extra={'updated_by': user, 'lock_version': trainer.lock_version + 1},
    )
    if changed:
        # Field names only: the values of address, contacts, personal number and IBAN are personal data.
        record_audit(actor=user, action='TRAINER_UPDATED', resource=trainer,
                     before=before, after=snapshot(trainer, TRAINER_AUDIT_FIELDS),
                     metadata={'changed_fields': changed})
    return trainer


def _valid_identity(*, user: User, personal_id_type: str | None, personal_id: str | None,
                    payout_iban: str | None, exclude_trainer: Trainer | None = None) -> dict:
    """Normalised personal number and IBAN, or a 422 field error (the values are never echoed back)."""
    personal_id, payout_iban = normalize(personal_id or ''), normalize(payout_iban or '')
    if not personal_id_type:
        raise _invalid('personal_id_type', 'required', 'Изберете ЕГН или ЛНЧ.')
    if not personal_id:
        raise _invalid('personal_id', 'required', 'Въведете ЕГН / ЛНЧ.')
    if error := personal_id_error(personal_id_type, personal_id):
        raise _invalid('personal_id', error.lower(), PERSONAL_ID_MESSAGES[(personal_id_type, error)])
    if not payout_iban:
        raise _invalid('payout_iban', 'required', 'Въведете IBAN.')
    if error := iban_error(payout_iban):
        raise _invalid('payout_iban', error.lower(), 'Невалиден IBAN — проверете символите.')

    others = Trainer.objects.filter(company=user.company, personal_id=personal_id)
    if exclude_trainer is not None:
        others = others.exclude(pk=exclude_trainer.pk)
    duplicate = others.first()
    if duplicate is not None:
        raise DomainError('TRAINER_DUPLICATE', 'A trainer with this personal number already exists.',
                          details={'trainer_id': str(duplicate.id), 'code': duplicate.code})
    return {'personal_id_type': personal_id_type, 'personal_id': personal_id, 'payout_iban': payout_iban}


def _invalid(field: str, code: str, message: str) -> ValidationError:
    """A field error: the API answers 422 VALIDATION_FAILED with it next to the form field."""
    return ValidationError({field: ValidationError(message, code=code)})


def _clean(value: str | None) -> str | None:
    """Trim text; an empty optional value is stored as NULL."""
    if value is None:
        return None
    return value.strip() or None
