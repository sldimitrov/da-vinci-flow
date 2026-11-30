import uuid

from django.db import models
from django.db.models import Q

from trainers.domain.choices import DeclarationStatus


class InsuranceDeclaration(models.Model):
    """The trainer's insurance and tax status for one assignment (spec 07 §6.4, form 02). Versioned.

    Agreed deviation (2026-10-21): the questions the form asks once (self-insured, pension,
    reduced work capacity, Q4 advance tax) are stored here; self-insured and pensioner are
    also copied into every month row on confirm, as spec 07 §6.5 keeps them per month.
    """

    Status = DeclarationStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey('trainers.TrainerAssignment', on_delete=models.PROTECT,
                                   related_name='declarations')
    version_no = models.IntegerField()
    status = models.CharField(max_length=32, choices=DeclarationStatus.choices, default=DeclarationStatus.DRAFT)
    declared_at = models.DateField(null=True, blank=True)        # the date the trainer signed it
    declared_place = models.CharField(max_length=100, null=True, blank=True)
    # Section 3: self-insured person (КСО).
    self_insured = models.BooleanField(null=True, blank=True)
    self_insured_basis = models.CharField(max_length=255, null=True, blank=True)
    self_insured_from = models.DateField(null=True, blank=True)
    # Section 5: pension.
    pensioner = models.BooleanField(null=True, blank=True)
    pension_granted_on = models.DateField(null=True, blank=True)
    pensioner_insurance_opt_in = models.BooleanField(null=True, blank=True)
    # Section 6: Q4 advance tax (spec 03 §4.1 TrainerTaxInstruction; kept here for now).
    q4_withholding_requested = models.BooleanField(null=True, blank=True)
    # Section 7: 50% or more reduced work capacity (no diagnosis is ever stored).
    reduced_work_capacity = models.BooleanField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    locked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'insurance_declarations'
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'version_no'], name='uq_insurance_declarations__version'),
            models.UniqueConstraint(fields=['assignment'], condition=Q(status=DeclarationStatus.CONFIRMED),
                                    name='uq_insurance_declarations__confirmed'),
            # At most one draft at a time (an implementation guard, not in spec 07).
            models.UniqueConstraint(fields=['assignment'], condition=Q(status=DeclarationStatus.DRAFT),
                                    name='uq_insurance_declarations__draft'),
            models.CheckConstraint(condition=Q(version_no__gte=1), name='ck_insurance_declarations__version'),
            models.CheckConstraint(condition=Q(status__in=DeclarationStatus.values),
                                   name='ck_insurance_declarations__status'),
            models.CheckConstraint(condition=~Q(status=DeclarationStatus.CONFIRMED) | Q(declared_at__isnull=False),
                                   name='ck_insurance_declarations__declared'),
        ]

    def __str__(self):
        return f'{self.assignment_id} v{self.version_no}'


class InsuranceMonthStatus(models.Model):
    """One service month of a declaration (spec 07 §6.5). NULL means "not answered" while a draft."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    declaration = models.ForeignKey('trainers.InsuranceDeclaration', on_delete=models.PROTECT, related_name='months')
    period_month = models.DateField()                            # first day of the month
    insured_on_other_ground = models.BooleanField(null=True, blank=True)
    other_ground_basis = models.CharField(max_length=255, null=True, blank=True)  # form column "Основание"
    other_income_known = models.BooleanField(null=True, blank=True)
    other_insurable_income = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    max_income_declared_reached = models.BooleanField(null=True, blank=True)  # NULL also = "Неизвестно"
    self_insured = models.BooleanField(null=True, blank=True)
    pensioner = models.BooleanField(null=True, blank=True)
    pensioner_insurance_opt_in = models.BooleanField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'insurance_month_statuses'
        ordering = ['period_month']
        constraints = [
            models.UniqueConstraint(fields=['declaration', 'period_month'], name='uq_insurance_months__month'),
            models.CheckConstraint(condition=Q(period_month__day=1), name='ck_insurance_months__first_day'),
            models.CheckConstraint(condition=Q(other_insurable_income__isnull=True) | Q(other_insurable_income__gte=0),
                                   name='ck_insurance_months__income'),
        ]

    def __str__(self):
        return f'{self.declaration_id} {self.period_month:%Y-%m}'
