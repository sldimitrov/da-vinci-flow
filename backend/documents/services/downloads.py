"""Record who downloaded a generated document (spec 10 §15: download "optional audit event").

Required here because the contract and the declaration print the trainer's full personal number
and IBAN (spec 09: RESTRICTED). The event names the document, never its contents.
"""
from django.db import models, transaction

from audit.services.record import record_audit
from core.models import User


@transaction.atomic
def export_download_record(*, user: User, export_type: str, filters: list[str], row_count: int) -> None:
    """A list export (e.g. TRAINERS) was downloaded. Only the names of the filters used, never their values:
    a search text can be a person's name."""
    company = user.company
    record_audit(actor=user, action='EXPORT_DOWNLOADED', resource_type='Company', resource_id=company.pk,
                 company=company, metadata={'export_type': export_type, 'filters': sorted(filters),
                                            'row_count': row_count})


@transaction.atomic
def document_download_record(*, user: User, resource: models.Model, document_type: str, template_name: str) -> None:
    record_audit(actor=user, action='DOCUMENT_DOWNLOADED', resource=resource, company=user.company,
                 metadata={'document_type': document_type, 'template': template_name})
