"""Trainer commands (spec 03 §5.1, spec 08 /trainers)."""
from uuid import UUID

from django.db import transaction

from audit.services.record import record_audit, snapshot
from core.models import User
from core.services.codes import next_code
from shared.domain.errors import DomainError
from shared.services.model_update import model_update
from trainers.models import Trainer

# Address and contact details are personal data and stay out of the audit trail.
TRAINER_AUDIT_FIELDS = ['code', 'first_name', 'middle_name', 'last_name', 'status']
# Master data an update may change. Status changes get their own commands.
TRAINER_UPDATE_FIELDS = ['first_name', 'middle_name', 'last_name', 'address', 'email', 'phone']


@transaction.atomic
def trainer_create(
    *,
    user: User,
    first_name: str,
    last_name: str,
    address: str,
    middle_name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
) -> Trainer:
    trainer = Trainer(
        company=user.company,
        code=next_code(user.company, 'TRN'),
        first_name=first_name.strip(),
        middle_name=_clean(middle_name),
        last_name=last_name.strip(),
        address=address.strip(),
        email=_clean(email),
        phone=_clean(phone),
        created_by=user,
    )
    trainer.full_clean()
    trainer.save()
    record_audit(actor=user, action='TRAINER_CREATED', resource=trainer,
                 after=snapshot(trainer, TRAINER_AUDIT_FIELDS))
    return trainer


@transaction.atomic
def trainer_update(*, user: User, trainer_id: UUID, data: dict) -> Trainer:
    """Change master data. Only the fields present in `data` are touched."""
    trainer = Trainer.objects.select_for_update().filter(company=user.company, pk=trainer_id).first()
    if trainer is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)

    before = snapshot(trainer, TRAINER_AUDIT_FIELDS)
    cleaned = {field: _clean(value) for field, value in data.items() if field in TRAINER_UPDATE_FIELDS}
    trainer, changed = model_update(
        instance=trainer, fields=TRAINER_UPDATE_FIELDS, data=cleaned,
        extra={'updated_by': user, 'lock_version': trainer.lock_version + 1},
    )
    if changed:
        # Field names only: the values of address and contacts are personal data.
        record_audit(actor=user, action='TRAINER_UPDATED', resource=trainer,
                     before=before, after=snapshot(trainer, TRAINER_AUDIT_FIELDS),
                     metadata={'changed_fields': changed})
    return trainer


def _clean(value: str | None) -> str | None:
    """Trim text; an empty optional value is stored as NULL."""
    if value is None:
        return None
    return value.strip() or None
