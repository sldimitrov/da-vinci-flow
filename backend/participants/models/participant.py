import uuid

from django.db import models
from django.db.models import Q

from participants.domain.choices import ParticipantStatus


class Participant(models.Model):
    """A course participant (spec 07 §7.1). No login, no ЕГН."""



    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='participants')
    code = models.CharField(max_length=32, editable=False)  # PRT-2026-0001
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(max_length=254, null=True, blank=True)
    phone = models.CharField(max_length=32, null=True, blank=True)
    status = models.CharField(max_length=32, choices=ParticipantStatus.choices, default=ParticipantStatus.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')

    class Meta:
        db_table = 'participants'
        constraints = [
            models.UniqueConstraint(fields=['company', 'code'], name='uq_participants__company_code'),
            models.CheckConstraint(condition=Q(status__in=ParticipantStatus.values),
                                   name='ck_participants__status_valid'),
        ]
        indexes = [
            models.Index(fields=['company', 'last_name', 'first_name'], name='ix_participants__company_name'),
        ]

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'

    def __str__(self):
        return f'{self.code} {self.full_name}'
