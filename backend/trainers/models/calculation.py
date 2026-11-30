import uuid

from django.db import models
from django.db.models import Q

from trainers.domain.choices import CalculationStatus


class FeeCalculation(models.Model):
    """The trainer's fee, calculated after the course (spec 07 §6.8 as changed by ADR-0002). Versioned.

    The gross comes from the revenue received for the course × the company's trainer part × the
    assignment's share, or an override with a reason. An approved row is locked. The contract is
    prepared from it afterwards (so there is no contract_id here). The net amount comes from the
    versioned legal rules (ADR-0003); the month detail and rule pins are in details_snapshot['net'].
    """

    Status = CalculationStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey('trainers.TrainerAssignment', on_delete=models.PROTECT,
                                   related_name='calculations')
    version_no = models.IntegerField()
    status = models.CharField(max_length=32, choices=CalculationStatus.choices, default=CalculationStatus.DRAFT)
    insurance_declaration = models.ForeignKey('trainers.InsuranceDeclaration', on_delete=models.PROTECT,
                                              related_name='calculations')
    currency = models.CharField(max_length=3)
    revenue_received = models.DecimalField(max_digits=18, decimal_places=2)
    fee_percent = models.DecimalField(max_digits=5, decimal_places=2)     # the trainers' part, e.g. 50.00
    share_percent = models.DecimalField(max_digits=5, decimal_places=2)   # this assignment's share of it
    suggested_gross = models.DecimalField(max_digits=18, decimal_places=2)
    gross_amount = models.DecimalField(max_digits=18, decimal_places=2)
    override_reason = models.TextField(null=True, blank=True)             # required when gross ≠ suggested
    # The net part (spec 07 §6.8, ADR-0003). Null on calculations made before it existed (gross only).
    planned_payment_date = models.DateField(null=True, blank=True)        # decides the tax quarter
    allocation_policy = models.CharField(max_length=32, null=True, blank=True)   # LAST_MONTH / ACCOUNTANT_MANUAL (EQUAL_MONTH before 2026-11-05)
    allocation_reason = models.TextField(null=True, blank=True)           # required for ACCOUNTANT_MANUAL
    recognized_expenses = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    insurable_base = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    employee_contributions = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    employer_contributions = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    tax_base = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    withheld_tax = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    net_amount = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    employer_total_cost = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    # The rule set of the payment date (tax); the per-month rule sets are pinned in details_snapshot.
    tax_rule_set = models.ForeignKey('legal.LegalRuleSet', on_delete=models.PROTECT, null=True, blank=True,
                                     related_name='+')
    details_snapshot = models.JSONField()
    calculated_at = models.DateTimeField(auto_now_add=True)
    calculated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    locked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'fee_calculations'
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'version_no'], name='uq_fee_calculations__version'),
            models.UniqueConstraint(fields=['assignment'], condition=Q(status=CalculationStatus.APPROVED),
                                    name='uq_fee_calculations__approved'),
            models.UniqueConstraint(fields=['assignment'], condition=Q(status=CalculationStatus.DRAFT),
                                    name='uq_fee_calculations__draft'),
            models.CheckConstraint(condition=Q(version_no__gte=1), name='ck_fee_calculations__version'),
            models.CheckConstraint(condition=Q(status__in=CalculationStatus.values),
                                   name='ck_fee_calculations__status'),
            models.CheckConstraint(condition=Q(revenue_received__gte=0) & Q(suggested_gross__gte=0)
                                   & Q(gross_amount__gte=0), name='ck_fee_calculations__amounts'),
            models.CheckConstraint(condition=Q(fee_percent__gte=0) & Q(fee_percent__lte=100)
                                   & Q(share_percent__gt=0) & Q(share_percent__lte=100),
                                   name='ck_fee_calculations__percents'),
            models.CheckConstraint(condition=Q(gross_amount=models.F('suggested_gross'))
                                   | Q(override_reason__isnull=False), name='ck_fee_calculations__override'),
            models.CheckConstraint(condition=Q(currency__regex=r'^[A-Z]{3}$'), name='ck_fee_calculations__currency'),
        ]
        indexes = [
            models.Index(fields=['assignment', 'status'], name='ix_fee_calc__assign_status'),
        ]

    def __str__(self):
        return f'{self.assignment_id}/{self.version_no}'
