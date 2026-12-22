"""Django admin (ADR-0005).

Trainers and assignments can be added and edited; the workflow (activate, complete, accept,
calculate, contract) goes through the app. Declarations, acceptances, calculations and
contracts are view-only: approved/locked records are never edited (AGENTS.md rule 4).
"""
from django.contrib import admin

from shared.admin_mixins import CompanyScopedAdmin, ReadOnlyAdmin, ReadOnlyInline
from trainers.admin_forms import AssignmentAdminForm, TrainerAdminForm
from trainers.domain.assignment_flow import TRANSITIONS
from trainers.models import (
    Acceptance,
    FeeCalculation,
    InsuranceDeclaration,
    InsuranceMonthStatus,
    Trainer,
    TrainerAssignment,
    TrainerContract,
)


class AssignmentOfTrainerInline(ReadOnlyInline):
    model = TrainerAssignment
    fk_name = 'trainer'
    fields = ('code', 'course', 'status', 'service_start_date', 'service_end_date', 'fee_share_percent')
    readonly_fields = fields


@admin.register(Trainer)
class TrainerAdmin(CompanyScopedAdmin):
    code_prefix = 'TRN'
    audit_name = 'TRAINER'
    audit_values = ('first_name', 'middle_name', 'last_name')  # the rest is personal data
    form = TrainerAdminForm
    exclude = None  # the form lists its fields
    list_display = ('code', 'first_name', 'last_name', 'email', 'phone', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'first_name', 'last_name', 'email')
    inlines = [AssignmentOfTrainerInline]

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        form.company = request.user.company
        return form


class CalculationInline(ReadOnlyInline):
    model = FeeCalculation
    fields = ('version_no', 'status', 'gross_amount', 'net_amount', 'planned_payment_date', 'approved_at')
    readonly_fields = fields


class ContractInline(ReadOnlyInline):
    model = TrainerContract
    fk_name = 'assignment'
    fields = ('contract_number', 'version_no', 'status', 'gross_fee', 'signed_at')
    readonly_fields = fields


@admin.register(TrainerAssignment)
class TrainerAssignmentAdmin(CompanyScopedAdmin):
    code_prefix = 'TAS'
    audit_name = 'ASSIGNMENT'
    audit_values = ('service_start_date', 'service_end_date', 'fee_share_percent')
    form = AssignmentAdminForm
    list_display = ('code', 'trainer', 'course', 'status', 'service_start_date', 'service_end_date',
                    'fee_share_percent')
    list_filter = ('status',)
    search_fields = ('code', 'trainer__first_name', 'trainer__last_name', 'course__code', 'course__name')
    list_select_related = ('trainer', 'course')
    inlines = [CalculationInline, ContractInline]

    def get_readonly_fields(self, request, obj=None):
        # Payment and D1/D6 marks have their own commands (ADR-0004).
        fields = super().get_readonly_fields(request, obj) + ('completed_at', 'paid_on', 'reported_at')
        # The fee was calculated and approved from these: fixed from then on, like in the app.
        if obj and obj.status not in TRANSITIONS['update_fee_share'].from_statuses:
            fields += ('service_start_date', 'service_end_date', 'fee_share_percent')
        # Trainer and course are fixed once the assignment exists.
        return fields + ('trainer', 'course') if obj else fields


class InsuranceMonthInline(ReadOnlyInline):
    model = InsuranceMonthStatus
    show_change_link = False
    fields = ('period_month', 'insured_on_other_ground', 'other_insurable_income', 'max_income_declared_reached',
              'self_insured', 'pensioner')
    readonly_fields = fields


@admin.register(InsuranceDeclaration)
class InsuranceDeclarationAdmin(ReadOnlyAdmin):
    list_display = ('assignment', 'version_no', 'status', 'declared_at', 'self_insured')
    list_filter = ('status',)
    search_fields = ('assignment__code',)
    inlines = [InsuranceMonthInline]


@admin.register(Acceptance)
class AcceptanceAdmin(ReadOnlyAdmin):
    list_display = ('assignment', 'version_no', 'status', 'acceptance_date')
    list_filter = ('status',)
    search_fields = ('assignment__code',)


@admin.register(FeeCalculation)
class FeeCalculationAdmin(ReadOnlyAdmin):
    list_display = ('assignment', 'version_no', 'status', 'gross_amount', 'net_amount', 'planned_payment_date')
    list_filter = ('status', 'allocation_policy')
    search_fields = ('assignment__code',)


@admin.register(TrainerContract)
class TrainerContractAdmin(ReadOnlyAdmin):
    list_display = ('contract_number', 'assignment', 'version_no', 'status', 'gross_fee', 'signed_at')
    list_filter = ('status',)
    search_fields = ('contract_number', 'assignment__code')
