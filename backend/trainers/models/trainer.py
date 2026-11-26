import uuid

from django.db import models
from django.db.models import Q

from trainers.domain.choices import TrainerStatus
from trainers.domain.identity import PersonalIdType


class Trainer(models.Model):
    """A trainer's master profile (spec 07 §6.1).

    The personal number (ЕГН / ЛНЧ) and payout IBAN are RESTRICTED (spec 09): the API only
    returns them masked, they never enter the audit trail, and only the document context reads
    them in full. Proof of concept: stored as plain text (ADR-0001 decision 5, 2026-10-24); they
    are nullable only for trainers created before 2026-10-24 — new ones must have both.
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
    personal_id_type = models.CharField(max_length=8, choices=PersonalIdType.choices, null=True, blank=True)
    personal_id = models.CharField(max_length=10, null=True, blank=True)     # 10 digits, no spaces
    payout_iban = models.CharField(max_length=34, null=True, blank=True)     # compact, upper-case
    # Only for an ЛНЧ (an ЕГН already holds the birth date): the pension rates depend on the birth year
    # (spec 11 §9, ADR-0003). Personal data: masked nowhere, never in the audit trail.
    birth_date = models.DateField(null=True, blank=True)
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
            # One trainer per personal number in a company (spec 07 §6.1; 409 TRAINER_DUPLICATE).
            models.UniqueConstraint(fields=['company', 'personal_id'], condition=Q(personal_id__isnull=False),
                                    name='uq_trainers__company_personal_id'),
            models.CheckConstraint(condition=Q(personal_id_type__isnull=True) | Q(personal_id_type__in=PersonalIdType.values),
                                   name='ck_trainers__personal_id_type'),
            models.CheckConstraint(condition=Q(personal_id__isnull=True) | Q(personal_id__regex=r'^[0-9]{10}$'),
                                   name='ck_trainers__personal_id_format'),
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
