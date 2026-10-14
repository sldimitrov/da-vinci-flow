import uuid

from django.db import models
from django.db.models import Q

from trainers.domain.choices import TrainerStatus


class Trainer(models.Model):
    """A trainer's master profile (spec 07 §6.1).

    Proof of concept: the personal ID (ЕГН) and payout IBAN columns are left out
    until field-level encryption is decided (ADR-0001 open decision 5, spec 09).
    """

    Status = TrainerStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='trainers')
    code = models.CharField(max_length=32, editable=False)  # TRN-2026-0001
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, null=True, blank=True)
    last_name = models.CharField(max_length=100)
    address = models.TextField()
    email = models.EmailField(max_length=254, null=True, blank=True)
    phone = models.CharField(max_length=32, null=True, blank=True)
    status = models.CharField(max_length=32, choices=TrainerStatus.choices, default=TrainerStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    lock_version = models.IntegerField(default=1)

    class Meta:
        db_table = 'trainers'
        constraints = [
            models.UniqueConstraint(fields=['company', 'code'], name='uq_trainers__company_code'),
            models.CheckConstraint(condition=Q(status__in=TrainerStatus.values), name='ck_trainers__status_valid'),
        ]
        indexes = [
            models.Index(fields=['company', 'status'], name='ix_trainers__company_status'),
            models.Index(fields=['company', 'last_name', 'first_name'], name='ix_trainers__name'),
        ]

    @property
    def full_name(self) -> str:
        return ' '.join(part for part in (self.first_name, self.middle_name, self.last_name) if part)

    def __str__(self):
        return f'{self.code} {self.full_name}'
