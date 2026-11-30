import uuid

from django.db import models
from django.db.models import Q

from participants.domain.choices import PlanStatus, PlanType


class PaymentPlan(models.Model):
    """How an enrollment is paid: once, or in installments (spec 07 §7.4).

    Installments must add up to total_amount (= the enrollment's agreed price);
    the service checks that before activation.
    """

    Type = PlanType
    Status = PlanStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    enrollment = models.OneToOneField('participants.Enrollment', on_delete=models.CASCADE, related_name='payment_plan')
    plan_type = models.CharField(max_length=32, choices=PlanType.choices)
    total_amount = models.DecimalField(max_digits=18, decimal_places=2)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=32, choices=PlanStatus.choices, default=PlanStatus.ACTIVE)

    class Meta:
        db_table = 'payment_plans'
        constraints = [
            models.CheckConstraint(condition=Q(plan_type__in=PlanType.values), name='ck_payment_plans__type_valid'),
            models.CheckConstraint(condition=Q(status__in=PlanStatus.values), name='ck_payment_plans__status_valid'),
            models.CheckConstraint(condition=Q(total_amount__gte=0), name='ck_payment_plans__total_non_negative'),
        ]


class Installment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(PaymentPlan, on_delete=models.CASCADE, related_name='installments')
    sequence_no = models.IntegerField()
    due_date = models.DateField()
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    description = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = 'installments'
        ordering = ['sequence_no']
        constraints = [
            models.UniqueConstraint(fields=['plan', 'sequence_no'], name='uq_installments__plan_sequence'),
            models.CheckConstraint(condition=Q(amount__gt=0), name='ck_installments__amount_positive'),
            models.CheckConstraint(condition=Q(sequence_no__gte=1), name='ck_installments__sequence_positive'),
        ]
        indexes = [models.Index(fields=['due_date'], name='ix_installments__due_date')]
