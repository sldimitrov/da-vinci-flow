"""Company settings: who signs documents for the company, and where (contract 01, protocol 03), and the
trainers' part of course revenue (ADR-0002)."""
from django.db import transaction

from audit.services.record import record_audit
from core.models import Company, User
from shared.services.model_update import model_update

# What the company's admin may change in the app. Legal name, ЕИК and address come from the
# company's registration and are set when the company is created.
COMPANY_SETTINGS_FIELDS = ['representative_name', 'representative_title', 'signing_place', 'notification_email',
                           'trainer_fee_percent']


@transaction.atomic
def company_update(*, user: User, data: dict) -> Company:
    """Change the user's own company settings; only the fields present in `data` are touched."""
    company = Company.objects.select_for_update().get(pk=user.company_id)
    cleaned = {field: (value.strip() or None) if isinstance(value, str) else value
               for field, value in data.items() if field in COMPANY_SETTINGS_FIELDS}
    company, changed = model_update(instance=company, fields=COMPANY_SETTINGS_FIELDS, data=cleaned,
                                    extra={'lock_version': company.lock_version + 1})
    if changed:
        # Field names only: the representative's name is personal data.
        record_audit(actor=user, action='COMPANY_UPDATED', resource=company, company=company,
                     metadata={'changed_fields': changed})
    return company
