"""Trainer assignment and contract APIs (spec 08 §8): one class per operation.

Every command returns the assignment workspace payload, so the UI can redraw
the whole page (status, contract, allowed_actions) from one response.
"""
import datetime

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
from trainers.domain.choices import AssignmentStatus, ContractStatus, DeclarationStatus, TrainerStatus
from trainers.domain.declaration_rules import declaration_actions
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
from trainers.selectors.declarations import declaration_blockers, declaration_current
from trainers.services.assignments import (
    assignment_activate,
    assignment_cancel,
    assignment_complete,
    assignment_contract_prepare,
    assignment_create,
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


DECLARATION_ACTIONS = ['create_declaration', 'update_declaration', 'confirm_declaration']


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
        completed_at = serializers.DateTimeField(allow_null=True)
        notes = serializers.CharField(allow_null=True)
        created_at = serializers.DateTimeField()
        lock_version = serializers.IntegerField()
        # The latest contract version; null until a contract is prepared.
        contract = ContractSerializer(allow_null=True)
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

    @extend_schema(operation_id='trainer_assignments_create', tags=TAGS, request=InputSerializer,
                   responses={201: TrainerAssignmentDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = assignment_create(user=request.user, **serializer.validated_data)
        return assignment_workspace_response(request, assignment.id, status.HTTP_201_CREATED)


class TrainerAssignmentContractPrepareApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerContractPrepare'

        gross_fee = money(min_value=0)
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
            'service_end_date', 'completed_at', 'notes', 'created_at', 'lock_version')},
        'contract': assignment_contract_current(assignment=assignment),
        'allowed_actions': allowed_actions(facts, codes),
        'blockers': blockers(facts),
        'declaration': declaration if can_read_declaration else None,
        'declaration_actions': declaration_actions(
            assignment_status=assignment.status, latest_status=declaration.status if declaration else None,
            ready=not missing, permission_codes=codes) if can_read_declaration else [],
        'declaration_blockers': missing if can_read_declaration else [],
    }).data


def assignment_workspace_response(request, assignment_id, http_status):
    """Re-read the assignment after a command and return its workspace payload."""
    assignment = assignment_get(user=request.user, assignment_id=assignment_id)
    return Response(assignment_detail_data(assignment, user=request.user), status=http_status)
