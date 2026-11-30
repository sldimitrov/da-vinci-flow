"""Trainer assignment and contract APIs (spec 08 §8): one class per operation.

Every command returns the assignment workspace payload, so the UI can redraw
the whole page (status, contract, allowed_actions) from one response.
"""
import datetime
from decimal import Decimal

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from documents.services.downloads import document_download_record
from documents.services.render import DOCX_MIME, docx_render
from shared.api.pagination import StandardPagination, get_paginated_response
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer
from shared.domain.dates import business_date
from trainers.domain.assignment_flow import TRANSITIONS, allowed_actions, blockers
from trainers.domain.choices import (
    AcceptanceStatus,
    AssignmentStatus,
    CalculationStatus,
    ContractStatus,
    DeclarationStatus,
    TrainerStatus,
)
from trainers.domain.declaration_rules import declaration_actions
from trainers.selectors.acceptances import acceptance_current
from trainers.selectors.assignments import (
    assignment_contract_current,
    assignment_facts,
    assignment_get,
    assignment_list,
)
from trainers.selectors.contract_document import (
    TEMPLATE_NAME,
    contract_document_context,
    contract_document_filename,
    contract_get,
)
from trainers.selectors.calculations import calculation_current, calculation_rows, fee_net_preview, fee_preview
from trainers.selectors.declarations import declaration_blockers, declaration_current
from trainers.services.assignments import (
    assignment_activate,
    assignment_cancel,
    assignment_complete,
    assignment_contract_prepare,
    assignment_create,
    assignment_fee_share_update,
    assignment_mark_paid,
    assignment_mark_reported,
    assignment_payment_undo,
    contract_sign,
)

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}
COMMAND_ERRORS = {**ERRORS, 404: ErrorResponseSerializer, 409: ErrorResponseSerializer,
                  422: ErrorResponseSerializer}
TAGS = ['trainer-assignments']


def money(**kwargs):
    return serializers.DecimalField(max_digits=18, decimal_places=2, coerce_to_string=True, **kwargs)


class TrainerRefSerializer(serializers.Serializer):
    """A trainer as shown inside an assignment (same contract in list and detail)."""

    class Meta:
        ref_name = 'AssignmentTrainerRef'

    id = serializers.UUIDField()
    code = serializers.CharField()
    full_name = serializers.CharField()
    status = serializers.ChoiceField(choices=TrainerStatus.choices)


class CourseRefSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'AssignmentCourseRef'

    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    currency = serializers.CharField()


class ContractSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'TrainerContract'

    id = serializers.UUIDField()
    contract_number = serializers.CharField()
    version_no = serializers.IntegerField()
    status = serializers.ChoiceField(choices=ContractStatus.choices)
    gross_fee = money()
    currency = serializers.CharField()
    effective_from = serializers.DateField()
    effective_to = serializers.DateField()
    payment_due_days = serializers.IntegerField()
    signed_at = serializers.DateTimeField(allow_null=True)
    # The business calendar day of signed_at, so clients never derive dates from UTC timestamps.
    signed_on = serializers.SerializerMethodField()

    @extend_schema_field(serializers.DateField(allow_null=True))
    def get_signed_on(self, contract) -> datetime.date | None:
        return business_date(contract.signed_at) if contract.signed_at else None


class DeclarationMonthSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'InsuranceDeclarationMonth'

    period_month = serializers.DateField()
    insured_on_other_ground = serializers.BooleanField(allow_null=True)
    other_ground_basis = serializers.CharField(allow_null=True)
    # false = the trainer answered "unknown"; null = not answered yet.
    other_income_known = serializers.BooleanField(allow_null=True)
    other_insurable_income = money(allow_null=True)
    max_income_declared_reached = serializers.BooleanField(allow_null=True)


class DeclarationSerializer(serializers.Serializer):
    """The trainer's insurance and tax status declaration (form 02). Null answers are "not answered"."""

    class Meta:
        ref_name = 'InsuranceDeclaration'

    id = serializers.UUIDField()
    version_no = serializers.IntegerField()
    status = serializers.ChoiceField(choices=DeclarationStatus.choices)
    declared_at = serializers.DateField(allow_null=True)
    declared_place = serializers.CharField(allow_null=True)
    self_insured = serializers.BooleanField(allow_null=True)
    self_insured_basis = serializers.CharField(allow_null=True)
    self_insured_from = serializers.DateField(allow_null=True)
    pensioner = serializers.BooleanField(allow_null=True)
    pension_granted_on = serializers.DateField(allow_null=True)
    pensioner_insurance_opt_in = serializers.BooleanField(allow_null=True)
    q4_withholding_requested = serializers.BooleanField(allow_null=True)
    reduced_work_capacity = serializers.BooleanField(allow_null=True)
    months = DeclarationMonthSerializer(many=True)


class DeclarationBlockerSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'InsuranceDeclarationBlocker'

    code = serializers.CharField()
    month = serializers.DateField(allow_null=True)


class AcceptanceSerializer(serializers.Serializer):
    """Acceptance of the completed work (protocol 03)."""

    class Meta:
        ref_name = 'Acceptance'

    id = serializers.UUIDField()
    version_no = serializers.IntegerField()
    status = serializers.ChoiceField(choices=AcceptanceStatus.choices)
    delivered_volume = serializers.CharField(allow_null=True)
    activities = serializers.CharField(allow_null=True)
    acceptance_date = serializers.DateField(allow_null=True)
    remarks = serializers.CharField(allow_null=True)


class NetFeeRowSerializer(serializers.Serializer):
    """One line of "where each euro goes"; labels, rates and reasons come from the backend."""

    class Meta:
        ref_name = 'NetFeeRow'

    key = serializers.CharField()
    label = serializers.CharField()
    rate_percent = serializers.CharField(allow_null=True)   # '6.58' → 6,58%
    amount = money()
    kind = serializers.ChoiceField(choices=['amount', 'deduction', 'subtotal', 'total', 'payer'])
    note = serializers.CharField(allow_null=True)


class NetFeeMonthSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'NetFeeMonth'

    month = serializers.DateField()
    rows = NetFeeRowSerializer(many=True)


class NetFeeBreakdownSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'NetFeeBreakdown'

    totals = NetFeeRowSerializer(many=True)
    months = NetFeeMonthSerializer(many=True)


class FeeCalculationSerializer(serializers.Serializer):
    """A stored fee calculation: gross (ADR-0002) and the net from the legal rules (ADR-0003)."""

    class Meta:
        ref_name = 'FeeCalculation'

    id = serializers.UUIDField()
    version_no = serializers.IntegerField()
    status = serializers.ChoiceField(choices=CalculationStatus.choices)
    currency = serializers.CharField()
    revenue_received = money()
    fee_percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=True)
    share_percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=True)
    suggested_gross = money()
    gross_amount = money()
    override_reason = serializers.CharField(allow_null=True)
    declaration_version = serializers.IntegerField(source='insurance_declaration.version_no')
    calculated_at = serializers.DateTimeField()
    approved_at = serializers.DateTimeField(allow_null=True)
    # Null on gross-only calculations made before the net calculation existed.
    planned_payment_date = serializers.DateField(allow_null=True)
    allocation_policy = serializers.CharField(allow_null=True)
    allocation_reason = serializers.CharField(allow_null=True)
    net_amount = money(allow_null=True)
    withheld_tax = money(allow_null=True)
    employee_contributions = money(allow_null=True)
    employer_contributions = money(allow_null=True)
    employer_total_cost = money(allow_null=True)
    breakdown = serializers.SerializerMethodField()

    @extend_schema_field(NetFeeBreakdownSerializer(allow_null=True))
    def get_breakdown(self, calculation) -> dict | None:
        rows = calculation_rows(calculation=calculation)
        return NetFeeBreakdownSerializer(rows).data if rows else None


class FeePreviewSerializer(serializers.Serializer):
    """What the fee would be if calculated now: nothing is stored."""

    class Meta:
        ref_name = 'FeePreview'

    revenue_received = money()
    fee_percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=True)
    share_percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=True)
    # All live assignments on the course; must be 100 before the fee can be calculated.
    course_shares_total = serializers.DecimalField(max_digits=7, decimal_places=2, coerce_to_string=True)
    suggested_gross = money()
    currency = serializers.CharField()
    # The net for the suggested gross with the default payment date; null with blockers when it can't be done.
    net_payment_date = serializers.DateField()
    net_breakdown = NetFeeBreakdownSerializer(allow_null=True)
    net_blockers = serializers.ListField(child=serializers.CharField())


DECLARATION_ACTIONS = ['create_declaration', 'update_declaration', 'confirm_declaration']
# Statuses where the fee preview is shown: before the fee is approved (and not on a cancelled assignment).
PREVIEW_STATUSES = {AssignmentStatus.DRAFT, AssignmentStatus.ACTIVE, AssignmentStatus.COMPLETED,
                    AssignmentStatus.ACCEPTED}


class TrainerAssignmentListApi(APIView):
    permission_classes = [Requires(Perm.TRAINER_READ)]
    pagination_class = StandardPagination

    class FilterSerializer(serializers.Serializer):
        status = serializers.ChoiceField(choices=AssignmentStatus.choices, required=False)
        course_id = serializers.UUIDField(required=False)
        trainer_id = serializers.UUIDField(required=False)

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentListItem'

        id = serializers.UUIDField()
        code = serializers.CharField()
        status = serializers.ChoiceField(choices=AssignmentStatus.choices)
        trainer = TrainerRefSerializer()
        course = CourseRefSerializer()
        service_start_date = serializers.DateField()
        service_end_date = serializers.DateField()
        # From the latest contract version; null until a contract is prepared.
        gross_fee = money(allow_null=True)
        fee_currency = serializers.CharField(allow_null=True)

    @extend_schema(operation_id='trainer_assignments_list', tags=TAGS, parameters=[
        FilterSerializer,
        OpenApiParameter('page', OpenApiTypes.INT), OpenApiParameter('page_size', OpenApiTypes.INT),
    ], responses={200: OutputSerializer(many=True), 422: ErrorResponseSerializer, **ERRORS})
    def get(self, request):
        filters = self.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        assignments = assignment_list(user=request.user, filters=filters.validated_data)
        return get_paginated_response(serializer_class=self.OutputSerializer, queryset=assignments,
                                      request=request, view=self)


class TrainerAssignmentDetailApi(APIView):
    permission_classes = [Requires(Perm.TRAINER_READ)]

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentDetail'

        id = serializers.UUIDField()
        code = serializers.CharField()
        status = serializers.ChoiceField(choices=AssignmentStatus.choices)
        trainer = TrainerRefSerializer()
        course = CourseRefSerializer()
        assignment_label = serializers.CharField(allow_null=True)
        service_start_date = serializers.DateField()
        service_end_date = serializers.DateField()
        fee_share_percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=True)
        completed_at = serializers.DateTimeField(allow_null=True)
        # Marked by hand (ADR-0004).
        paid_on = serializers.DateField(allow_null=True)
        reported_at = serializers.DateTimeField(allow_null=True)
        notes = serializers.CharField(allow_null=True)
        created_at = serializers.DateTimeField()
        lock_version = serializers.IntegerField()
        # The latest contract version; null until a contract is prepared.
        contract = ContractSerializer(allow_null=True)
        # The latest acceptance version; null until the acceptance is started.
        acceptance = AcceptanceSerializer(allow_null=True)
        # The approved calculation, else the open draft; null before the first calculation.
        calculation = FeeCalculationSerializer(allow_null=True)
        # Live numbers until the fee is approved; null afterwards.
        fee_preview = FeePreviewSerializer(allow_null=True)
        allowed_actions = serializers.ListField(child=serializers.ChoiceField(choices=sorted(TRANSITIONS)))
        # Why an action the status offers can't run yet, e.g. SERVICE_NOT_STARTED.
        blockers = serializers.ListField(child=serializers.CharField())
        # The latest declaration version; null if there is none or the user may not read compliance data.
        declaration = DeclarationSerializer(allow_null=True)
        declaration_actions = serializers.ListField(child=serializers.ChoiceField(choices=DECLARATION_ACTIONS))
        # What is still missing before the draft declaration can be confirmed.
        declaration_blockers = DeclarationBlockerSerializer(many=True)

    @extend_schema(operation_id='trainer_assignments_retrieve', tags=TAGS,
                   responses={200: OutputSerializer, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, assignment_id):
        assignment = assignment_get(user=request.user, assignment_id=assignment_id)
        if assignment is None:
            raise NotFound()
        return Response(assignment_detail_data(assignment, user=request.user))


class TrainerAssignmentCreateApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentCreate'

        trainer_id = serializers.UUIDField()
        course_id = serializers.UUIDField()
        # Default to the course dates.
        service_start_date = serializers.DateField(required=False)
        service_end_date = serializers.DateField(required=False)
        assignment_label = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)
        notes = serializers.CharField(required=False, allow_blank=True, allow_null=True)
        # Defaults to 100 (one trainer on the course).
        fee_share_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal('0.01'),
                                                     max_value=100, required=False)

    @extend_schema(operation_id='trainer_assignments_create', tags=TAGS, request=InputSerializer,
                   responses={201: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = assignment_create(user=request.user, **serializer.validated_data)
        return assignment_workspace_response(request, assignment.id, status.HTTP_201_CREATED)


class TrainerAssignmentUpdateApi(APIView):
    """Change the trainer's fee share until the fee is approved (added 2026-10-30, ADR-0002)."""

    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentUpdate'

        fee_share_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=Decimal('0.01'),
                                                     max_value=100)

    @extend_schema(operation_id='trainer_assignments_partial_update', tags=TAGS, request=InputSerializer,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def patch(self, request, assignment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment_fee_share_update(user=request.user, assignment_id=assignment_id, **serializer.validated_data)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class TrainerAssignmentContractPrepareApi(APIView):
    """The draft contract; the gross fee comes from the approved calculation (ADR-0002)."""

    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerContractPrepare'

        payment_due_days = serializers.IntegerField(min_value=0, max_value=365)

    @extend_schema(operation_id='trainer_assignments_contracts_create', tags=TAGS, request=InputSerializer,
                   responses={201: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment_contract_prepare(user=request.user, assignment_id=assignment_id, **serializer.validated_data)
        return assignment_workspace_response(request, assignment_id, status.HTTP_201_CREATED)


class ContractSignApi(APIView):
    permission_classes = [Requires(Perm.CONTRACT_APPROVE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerContractSign'

        signed_on = serializers.DateField(required=False)  # defaults to today

    @extend_schema(operation_id='contracts_sign', tags=TAGS, request=InputSerializer,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, contract_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        contract = contract_sign(user=request.user, contract_id=contract_id, **serializer.validated_data)
        return assignment_workspace_response(request, contract.assignment_id, status.HTTP_200_OK)


class TrainerAssignmentActivateApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    @extend_schema(operation_id='trainer_assignments_activate', tags=TAGS, request=None,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        assignment_activate(user=request.user, assignment_id=assignment_id)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class TrainerAssignmentCompleteApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    @extend_schema(operation_id='trainer_assignments_complete', tags=TAGS, request=None,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        assignment_complete(user=request.user, assignment_id=assignment_id)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class TrainerAssignmentCancelApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentCancel'

        reason = serializers.CharField(max_length=1000)

    @extend_schema(operation_id='trainer_assignments_cancel', tags=TAGS, request=InputSerializer,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment_cancel(user=request.user, assignment_id=assignment_id, **serializer.validated_data)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class TrainerAssignmentMarkPaidApi(APIView):
    """CONTRACTED → PAID: the net fee was paid outside the system (ADR-0004)."""

    permission_classes = [Requires(Perm.PAYOUT_CONFIRM)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentMarkPaid'

        paid_on = serializers.DateField()

    @extend_schema(operation_id='trainer_assignments_mark_paid', tags=TAGS, request=InputSerializer,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment_mark_paid(user=request.user, assignment_id=assignment_id, **serializer.validated_data)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class TrainerAssignmentPaymentUndoApi(APIView):
    """PAID → CONTRACTED for a payment marked by mistake; a reason is required."""

    permission_classes = [Requires(Perm.PAYOUT_CONFIRM)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerAssignmentPaymentUndo'

        reason = serializers.CharField(max_length=1000)

    @extend_schema(operation_id='trainer_assignments_undo_payment', tags=TAGS, request=InputSerializer,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment_payment_undo(user=request.user, assignment_id=assignment_id, **serializer.validated_data)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class TrainerAssignmentMarkReportedApi(APIView):
    """PAID → REPORTED: D1 / D6 filed outside the system."""

    permission_classes = [Requires(Perm.COMPLIANCE_WRITE)]

    @extend_schema(operation_id='trainer_assignments_mark_reported', tags=TAGS, request=None,
                   responses={200: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, assignment_id):
        assignment_mark_reported(user=request.user, assignment_id=assignment_id)
        return assignment_workspace_response(request, assignment_id, status.HTTP_200_OK)


class ContractDocumentApi(APIView):
    """The contract filled in from the data, as DOCX (proof of concept: generated on request, not stored).

    Spec 10 later adds stored, versioned GeneratedDocuments and PDF; this is the preview step.
    """

    permission_classes = [Requires(Perm.TRAINER_READ)]

    @extend_schema(operation_id='contracts_document', tags=TAGS,
                   responses={(200, DOCX_MIME): OpenApiTypes.BINARY, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, contract_id):
        contract = contract_get(user=request.user, contract_id=contract_id)
        if contract is None:
            raise NotFound()
        content = docx_render(template_name=TEMPLATE_NAME, context=contract_document_context(contract=contract))
        document_download_record(user=request.user, resource=contract, document_type='TRAINER_CONTRACT',
                                 template_name=TEMPLATE_NAME)
        response = HttpResponse(content, content_type=DOCX_MIME)
        response['Content-Disposition'] = f'attachment; filename="{contract_document_filename(contract=contract)}"'
        return response


def assignment_detail_data(assignment, *, user) -> dict:
    """The assignment workspace payload (spec 08 §11): core, refs, current contract, actions, blockers."""
    facts = assignment_facts(assignment=assignment)
    codes = get_permission_codes(user)
    declaration = declaration_current(assignment=assignment)
    missing = declaration_blockers(declaration=declaration)         if declaration and declaration.status == DeclarationStatus.DRAFT else []
    can_read_declaration = Perm.COMPLIANCE_READ in codes
    return TrainerAssignmentDetailApi.OutputSerializer({
        **{field: getattr(assignment, field) for field in (
            'id', 'code', 'status', 'trainer', 'course', 'assignment_label', 'service_start_date',
            'service_end_date', 'fee_share_percent', 'completed_at', 'paid_on', 'reported_at', 'notes',
            'created_at', 'lock_version')},
        'contract': assignment_contract_current(assignment=assignment),
        'acceptance': acceptance_current(assignment=assignment),
        'calculation': calculation_current(assignment=assignment),
        'fee_preview': fee_preview_data(assignment) if assignment.status in PREVIEW_STATUSES else None,
        'allowed_actions': allowed_actions(facts, codes),
        'blockers': blockers(facts),
        'declaration': declaration if can_read_declaration else None,
        'declaration_actions': declaration_actions(
            assignment_status=assignment.status, latest_status=declaration.status if declaration else None,
            ready=not missing, permission_codes=codes) if can_read_declaration else [],
        'declaration_blockers': missing if can_read_declaration else [],
    }).data


def fee_preview_data(assignment) -> dict:
    gross = fee_preview(assignment=assignment)
    net = fee_net_preview(assignment=assignment, gross=gross.suggested_gross)
    return {**vars(gross), 'net_payment_date': net.payment_date, 'net_breakdown': net.rows,
            'net_blockers': net.blockers}


def assignment_workspace_response(request, assignment_id, http_status):
    """Re-read the assignment after a command and return its workspace payload."""
    assignment = assignment_get(user=request.user, assignment_id=assignment_id)
    return Response(assignment_detail_data(assignment, user=request.user), status=http_status)
