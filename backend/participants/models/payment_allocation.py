import uuid

from django.db import models
from django.db.models import Q

from participants.domain.choices import AllocationKind, AllocationSource


class PaymentAllocation(models.Model):
    """A confirmed payment of one installment, or the reversal of one (spec 07 §7.5).

    Append-only: a mistake is fixed with a REVERSAL row, never by editing or
    deleting. MVP: payments are confirmed by hand (source MANUAL); there is no
    bank transaction yet, so bank_transaction_id from the spec is left out
    until bank import exists. received_on is the day the money arrived.
    """

    Kind = AllocationKind
    Source = AllocationSource

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enrollment = models.ForeignKey('participants.Enrollment', on_delete=models.PROTECT, related_name='allocations')
    installment = models.ForeignKey('participants.Installment', on_delete=models.PROTECT, null=True, blank=True,
                                    related_name='allocations')
    kind = models.CharField(max_length=24, choices=AllocationKind.choices)
    source = models.CharField(max_length=32, choices=AllocationSource.choices, default=AllocationSource.MANUAL)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    received_on = models.DateField()
    reverses_allocation = models.OneToOneField('self', on_delete=models.PROTECT, null=True, blank=True,
                                               related_name='reversed_by')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'payment_allocations'
        ordering = ['created_at']
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name='ck_payment_allocations__amount_positive'),
            models.CheckConstraint(condition=Q(kind__in=AllocationKind.values), name='ck_payment_allocations__kind_valid'),
            models.CheckConstraint(condition=Q(source__in=AllocationSource.values),
                                   name='ck_payment_allocations__source_valid'),
            models.CheckConstraint(condition=~Q(kind=AllocationKind.INSTALLMENT) | Q(installment__isnull=False),
                                   name='ck_payment_allocations__installment_required'),
            models.CheckConstraint(condition=~Q(kind=AllocationKind.REVERSAL) | Q(reverses_allocation__isnull=False),
                                   name='ck_payment_allocations__reversal_target_required'),
        ]
        # Django caps index names at 30 characters, hence the shortened prefix.
        indexes = [
            models.Index(fields=['enrollment'], name='ix_pay_alloc__enrollment'),
            models.Index(fields=['installment'], name='ix_pay_alloc__installment',
                         condition=Q(installment__isnull=False)),
        ]
