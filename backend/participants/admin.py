"""Django admin (ADR-0005).

Participants, payers and enrollments can be added and edited. An enrollment's price, payment
plan and activation go through the app (participants.services.enrollments); payment plans and
payments are view-only (payments are append-only, AGENTS.md rule 4).
"""
from django.contrib import admin

from participants.admin_forms import EnrollmentAdminForm
from participants.models import Enrollment, Installment, Participant, Payer, PaymentAllocation, PaymentPlan
from shared.admin_mixins import AuditedAdmin, CompanyScopedAdmin, ReadOnlyAdmin, ReadOnlyInline


class EnrollmentOfParticipantInline(ReadOnlyInline):
    model = Enrollment
    fk_name = 'participant'
    fields = ('code', 'course', 'agreed_price', 'currency', 'status')
    readonly_fields = fields


@admin.register(Participant)
class ParticipantAdmin(CompanyScopedAdmin):
    code_prefix = 'PRT'
    audit_name = 'PARTICIPANT'
    list_display = ('code', 'first_name', 'last_name', 'email', 'phone', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'first_name', 'last_name', 'email')
    inlines = [EnrollmentOfParticipantInline]


@admin.register(Payer)
class PayerAdmin(CompanyScopedAdmin):
    audit_name = 'PAYER'
    list_display = ('display_name', 'type', 'company_identifier', 'email', 'status')
    list_filter = ('type', 'status')
    search_fields = ('display_name', 'company_identifier', 'email')

    def save_model(self, request, obj, form, change):
        # A payer has no code.
        if not change:
            obj.company = request.user.company
            obj.created_by = request.user
            return AuditedAdmin.save_model(self, request, obj, form, change)
        return super().save_model(request, obj, form, change)


class PaymentPlanInline(ReadOnlyInline):
    model = PaymentPlan
    fields = ('plan_type', 'total_amount', 'currency', 'status')
    readonly_fields = fields


class AllocationInline(ReadOnlyInline):
    model = PaymentAllocation
    fk_name = 'enrollment'
    show_change_link = False
    fields = ('kind', 'installment', 'amount', 'received_on', 'reverses_allocation', 'created_at')
    readonly_fields = fields


@admin.register(Enrollment)
class EnrollmentAdmin(CompanyScopedAdmin):
    code_prefix = 'ENR'
    audit_name = 'ENROLLMENT'
    audit_values = ('payer_mode', 'invoice_requested')
    form = EnrollmentAdminForm
    exclude = None  # the form lists its fields
    list_display = ('code', 'participant', 'course', 'payer_mode', 'agreed_price', 'currency', 'status')
    list_filter = ('status', 'payer_mode')
    search_fields = ('code', 'participant__first_name', 'participant__last_name', 'course__code', 'course__name')
    list_select_related = ('participant', 'course')
    inlines = [PaymentPlanInline, AllocationInline]

    def get_readonly_fields(self, request, obj=None):
        fields = super().get_readonly_fields(request, obj) + (
            'list_price_snapshot', 'discount_amount', 'agreed_price', 'currency', 'registered_at')
        # Course and participant are fixed once the enrollment exists.
        return fields + ('course', 'participant') if obj else fields

    def save_model(self, request, obj, form, change):
        if not change:
            obj.currency = obj.course.currency  # same as participants.services.enrollments
        super().save_model(request, obj, form, change)


class InstallmentInline(ReadOnlyInline):
    model = Installment
    show_change_link = False
    fields = ('sequence_no', 'due_date', 'amount', 'description')
    readonly_fields = fields


@admin.register(PaymentPlan)
class PaymentPlanAdmin(ReadOnlyAdmin):
    list_display = ('enrollment', 'plan_type', 'total_amount', 'currency', 'status')
    list_filter = ('plan_type', 'status')
    inlines = [InstallmentInline]


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(ReadOnlyAdmin):
    list_display = ('enrollment', 'kind', 'installment', 'amount', 'received_on', 'created_at')
    list_filter = ('kind',)
    search_fields = ('enrollment__code',)
