import uuid

from django.db import models
from django.db.models import F, Q

from trainers.domain.choices import ContractStatus, PaymentEvent


class TrainerContract(models.Model):
    """A versioned contract snapshot of an assignment (spec 07 §6.3).

    Proof of concept: only version 1, prepared from the approved fee calculation and marked as
    signed; no stored documents and no amendments yet.
    """

    Status = ContractStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey('trainers.TrainerAssignment', on_delete=models.PROTECT, related_name='contracts')
    contract_number = models.CharField(max_length=64)  # TAS-2026-0001/1
    version_no = models.IntegerField()
    status = models.CharField(max_length=32, choices=ContractStatus.choices, default=ContractStatus.DRAFT)
    gross_fee = models.DecimalField(max_digits=18, decimal_places=2)
    # The approved calculation the gross was taken from (ADR-0002); null on contracts made before it.
    fee_calculation = models.ForeignKey('trainers.FeeCalculation', on_delete=models.PROTECT, null=True, blank=True,
                                        related_name='contracts')
    currency = models.CharField(max_length=3)
    effective_from = models.DateField()
    effective_to = models.DateField()
    payment_event = models.CharField(max_length=32, choices=PaymentEvent.choices,
                                     default=PaymentEvent.AFTER_ACCEPTANCE)
    payment_due_days = models.IntegerField()
    signed_at = models.DateTimeField(null=True, blank=True)
    supersedes_contract = models.OneToOneField('self', on_delete=models.PROTECT, null=True, blank=True,
                                               related_name='superseded_by')
    terms_snapshot = models.JSONField()
    locked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'trainer_contracts'
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'version_no'], name='uq_trainer_contracts__version'),
            models.UniqueConstraint(fields=['assignment'], condition=Q(status=ContractStatus.SIGNED),
                                    name='uq_trainer_contracts__one_signed'),
            models.CheckConstraint(condition=Q(version_no__gte=1), name='ck_trainer_contracts__version'),
            models.CheckConstraint(condition=Q(effective_to__gte=F('effective_from')),
                                   name='ck_trainer_contracts__period'),
            models.CheckConstraint(condition=Q(gross_fee__gte=0) & Q(payment_due_days__gte=0),
                                   name='ck_trainer_contracts__amounts'),
            models.CheckConstraint(condition=Q(status__in=ContractStatus.values),
                                   name='ck_trainer_contracts__status'),
            models.CheckConstraint(condition=Q(payment_event__in=PaymentEvent.values),
                                   name='ck_trainer_contracts__event'),
            models.CheckConstraint(condition=Q(currency__regex=r'^[A-Z]{3}$'), name='ck_trainer_contracts__currency'),
        ]
        indexes = [
            models.Index(fields=['assignment', 'status'], name='ix_tr_contract__assign_status'),
        ]

    def __str__(self):
        return self.contract_number
