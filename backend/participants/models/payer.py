import uuid

from django.db import models
from django.db.models import Q

from participants.domain.choices import PayerStatus, PayerType


class Payer(models.Model):
    """Someone other than the participant who pays, e.g. a parent or a company (spec 07 §7.2)."""

    Type = PayerType
    Status = PayerStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='payers')
    type = models.CharField(max_length=32, choices=PayerType.choices, default=PayerType.PERSON)
    display_name = models.CharField(max_length=255)
    # ЕИК, only for organizations.
    company_identifier = models.CharField(max_length=32, null=True, blank=True)
    billing_address = models.TextField(null=True, blank=True)
    email = models.EmailField(max_length=254, null=True, blank=True)
    phone = models.CharField(max_length=32, null=True, blank=True)
    status = models.CharField(max_length=32, choices=PayerStatus.choices, default=PayerStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')

    class Meta:
        db_table = 'payers'
        constraints = [
            models.CheckConstraint(condition=Q(type__in=PayerType.values), name='ck_payers__type_valid'),
            models.CheckConstraint(condition=Q(status__in=PayerStatus.values), name='ck_payers__status_valid'),
            models.UniqueConstraint(
                fields=['company', 'company_identifier'],
                condition=Q(company_identifier__isnull=False),
                name='uq_payers__company_identifier',
            ),
        ]

    def __str__(self):
        return self.display_name
