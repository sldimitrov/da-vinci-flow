import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone


class CompanyStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'


class Company(models.Model):
    """The legal entity and root of the company scope (spec 07 §4.1)."""

    Status = CompanyStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    legal_name = models.CharField(max_length=255)
    # ЕИК: the company's registration number.
    eik = models.CharField(max_length=32)
    registered_address = models.TextField()
    # ISO 4217 code, e.g. EUR.
    default_currency = models.CharField(max_length=3)
    status = models.CharField(max_length=32, choices=CompanyStatus.choices, default=CompanyStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    # Set on change only, so it stays empty until the first update.
    updated_at = models.DateTimeField(null=True, blank=True)
    lock_version = models.IntegerField(default=1)

    class Meta:
        db_table = 'companies'
        verbose_name_plural = 'companies'
        constraints = [
            models.UniqueConstraint(fields=['eik'], name='uq_companies__eik'),
            models.CheckConstraint(
                condition=Q(default_currency__regex=r'^[A-Z]{3}$'),
                name='ck_companies__default_currency_iso',
            ),
            models.CheckConstraint(
                condition=Q(status__in=CompanyStatus.values),
                name='ck_companies__status_valid',
            ),
        ]

    def __str__(self):
        return self.legal_name

    def save(self, *args, **kwargs):
        if not self._state.adding:
            self.updated_at = timezone.now()
        super().save(*args, **kwargs)
