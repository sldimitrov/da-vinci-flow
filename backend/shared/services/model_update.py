"""Generic field update for services (HackSoft styleguide, Cookbook: "Handling updates with a service").

    trainer, changed = model_update(
        instance=trainer, fields=['first_name', 'address'], data=validated_data,
        extra={'updated_by': user, 'lock_version': trainer.lock_version + 1},
    )

Only the listed fields are taken from `data`, and only when present and different.
If nothing changed, nothing is saved. Otherwise the instance is validated with
full_clean() and saved with update_fields, together with `updated_at` (when the
model has one) and the `extra` values.

Differs from the styleguide in one way: it returns the names of the changed
fields instead of a bool, so the service can put them in the audit event.
Business side effects (audit, status rules) stay in the calling service.
"""
from django.db import models
from django.utils import timezone


def model_update[M: models.Model](
    *, instance: M, fields: list[str], data: dict, extra: dict | None = None,
) -> tuple[M, list[str]]:
    changed = []
    for field in fields:
        if field not in data:
            continue
        if getattr(instance, field) != data[field]:
            setattr(instance, field, data[field])
            changed.append(field)

    if not changed:
        return instance, []

    update_fields = list(changed)
    for field, value in (extra or {}).items():
        setattr(instance, field, value)
        update_fields.append(field)
    if any(f.name == 'updated_at' for f in instance._meta.get_fields()) and 'updated_at' not in update_fields:
        instance.updated_at = timezone.now()
        update_fields.append('updated_at')

    instance.full_clean()
    instance.save(update_fields=update_fields)
    return instance, changed
