"""Acceptance and fee calculation APIs (spec 08 §8; ADR-0002). One class per operation.

Commands return the assignment workspace payload, like the other assignment commands.
"""
from decimal import Decimal

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.views import APIView

from core.rbac import Perm
from documents.services.downloads import document_download_record
from documents.services.render import DOCX_MIME, docx_render
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer
from trainers.api.assignment_views import TrainerAssignmentDetailApi, assignment_workspace_response
from trainers.domain.choices import AcceptanceStatus
from trainers.selectors.acceptance_document import (
    TEMPLATE_NAME,
    acceptance_document_context,
    acceptance_document_filename,
)
from trainers.selectors.acceptances import acceptance_get
from trainers.services.acceptances import acceptance_finalize, acceptance_start
from trainers.services.calculations import calculation_approve, calculation_create

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer, 404: ErrorResponseSerializer,
          409: ErrorResponseSerializer, 422: ErrorResponseSerializer}
WORKSPACE = TrainerAssignmentDetailApi.OutputSerializer


class AcceptanceCreateApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    @extend_schema(operation_id='trainer_assignments_acceptances_create', tags=['acceptances'], request=None,
                   responses={201: WORKSPACE, **ERRORS})
    def post(self, request, assignment_id):
        acceptance_start(user=request.user, assignment_id=assignment_id)
        return assignment_workspace_response(request, assignment_id, status.HTTP_201_CREATED)


class AcceptanceFinalizeApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'AcceptanceFinalize'

        result = serializers.ChoiceField(choices=[AcceptanceStatus.ACCEPTED, AcceptanceStatus.ACCEPTED_WITH_REMARKS,
                                                  AcceptanceStatus.REJECTED])
        acceptance_date = serializers.DateField()
        delivered_volume = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=2000)
        activities = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=4000)
        # Required unless the result is ACCEPTED (the remarks, or the corrections needed).
        remarks = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=4000)

    @extend_schema(operation_id='acceptances_finalize', tags=['acceptances'], request=InputSerializer,
                   responses={200: WORKSPACE, **ERRORS})
    def post(self, request, acceptance_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        acceptance = acceptance_finalize(user=request.user, acceptance_id=acceptance_id,
                                         **serializer.validated_data)
        return assignment_workspace_response(request, acceptance.assignment_id, status.HTTP_200_OK)


class AcceptanceDocumentApi(APIView):
    """Protocol 03 filled from the data, as DOCX (proof of concept: generated on request, not stored)."""

    permission_classes = [Requires(Perm.TRAINER_READ)]

    @extend_schema(operation_id='acceptances_document', tags=['acceptances'],
                   responses={(200, DOCX_MIME): OpenApiTypes.BINARY, 401: ErrorResponseSerializer,
                              403: ErrorResponseSerializer, 404: ErrorResponseSerializer})
    def get(self, request, acceptance_id):
        acceptance = acceptance_get(user=request.user, acceptance_id=acceptance_id)
        if acceptance is None or acceptance.status == AcceptanceStatus.DRAFT:
            raise NotFound()  # the protocol records a result; a draft has none
        content = docx_render(template_name=TEMPLATE_NAME,
                              context=acceptance_document_context(acceptance=acceptance))
        document_download_record(user=request.user, resource=acceptance, document_type='ACCEPTANCE_PROTOCOL',
                                 template_name=TEMPLATE_NAME)
        response = HttpResponse(content, content_type=DOCX_MIME)
        response['Content-Disposition'] = (
            f'attachment; filename="{acceptance_document_filename(acceptance=acceptance)}"')
        return response


class MonthAmountSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'FeeCalculationMonthAmount'

    month = serializers.DateField()   # any day of the month
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal('0'))


class CalculationCreateApi(APIView):
    permission_classes = [Requires(Perm.CALCULATION_RUN)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'FeeCalculationCreate'

        # Leave out to use the suggested gross; a different amount needs override_reason.
        gross_override = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=Decimal('0'),
                                                  required=False, allow_null=True)
        override_reason = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=1000)
        # Decides the tax quarter (Q4: no advance tax without a written request). Default: today + 14 days.
        planned_payment_date = serializers.DateField(required=False, allow_null=True)
        # One amount per service month instead of the whole fee in the last month; needs allocation_reason.
        month_amounts = MonthAmountSerializer(many=True, required=False, allow_null=True)
        allocation_reason = serializers.CharField(required=False, allow_blank=True, allow_null=True, max_length=1000)

    @extend_schema(operation_id='trainer_assignments_calculations_create', tags=['calculations'],
                   request=InputSerializer, responses={201: WORKSPACE, **ERRORS})
    def post(self, request, assignment_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        calculation_create(user=request.user, assignment_id=assignment_id, **serializer.validated_data)
        return assignment_workspace_response(request, assignment_id, status.HTTP_201_CREATED)


class CalculationApproveApi(APIView):
    permission_classes = [Requires(Perm.CALCULATION_APPROVE)]

    @extend_schema(operation_id='calculations_approve', tags=['calculations'], request=None,
                   responses={200: WORKSPACE, **ERRORS})
    def post(self, request, calculation_id):
        calculation = calculation_approve(user=request.user, calculation_id=calculation_id)
        return assignment_workspace_response(request, calculation.assignment_id, status.HTTP_200_OK)
