"""Insurance declaration APIs (spec 08 §8; the PATCH and document endpoints were added 2026-10-21).

Commands return the assignment workspace payload, like the other assignment commands.
"""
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
from trainers.selectors.declaration_document import (
    TEMPLATE_NAME,
    declaration_document_context,
    declaration_document_filename,
)
from trainers.selectors.declarations import declaration_get
from trainers.services.declarations import declaration_confirm, declaration_create, declaration_update

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer, 404: ErrorResponseSerializer,
          409: ErrorResponseSerializer, 422: ErrorResponseSerializer}
TAGS = ['insurance-declarations']
WORKSPACE = TrainerAssignmentDetailApi.OutputSerializer


class MonthInputSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'InsuranceDeclarationMonthUpdate'

    period_month = serializers.DateField()
    insured_on_other_ground = serializers.BooleanField(required=False, allow_null=True)
    other_ground_basis = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=255)
    other_income_known = serializers.BooleanField(required=False, allow_null=True)
    other_insurable_income = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0,
                                                      required=False, allow_null=True)
    max_income_declared_reached = serializers.BooleanField(required=False, allow_null=True)


class DeclarationCreateApi(APIView):
    """B-CMD-06 (start): a new draft, pre-filled from the confirmed version if there is one."""

    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    @extend_schema(operation_id='trainer_assignments_insurance_declarations_create', tags=TAGS, request=None,
                   responses={201: WORKSPACE, **ERRORS})
    def post(self, request, assignment_id):
        declaration_create(user=request.user, assignment_id=assignment_id)
        return assignment_workspace_response(request, assignment_id, status.HTTP_201_CREATED)


class DeclarationUpdateApi(APIView):
    permission_classes = [Requires(Perm.ASSIGNMENT_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'InsuranceDeclarationUpdate'

        # Every field is optional: only what is sent is changed. null clears an answer.
        declared_at = serializers.DateField(required=False, allow_null=True)
        declared_place = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=100)
        self_insured = serializers.BooleanField(required=False, allow_null=True)
        self_insured_basis = serializers.CharField(required=False, allow_null=True, allow_blank=True, max_length=255)
        self_insured_from = serializers.DateField(required=False, allow_null=True)
        pensioner = serializers.BooleanField(required=False, allow_null=True)
        pension_granted_on = serializers.DateField(required=False, allow_null=True)
        pensioner_insurance_opt_in = serializers.BooleanField(required=False, allow_null=True)
        q4_withholding_requested = serializers.BooleanField(required=False, allow_null=True)
        reduced_work_capacity = serializers.BooleanField(required=False, allow_null=True)
        months = MonthInputSerializer(many=True, required=False)

    @extend_schema(operation_id='insurance_declarations_partial_update', tags=TAGS, request=InputSerializer,
                   responses={200: WORKSPACE, **ERRORS})
    def patch(self, request, declaration_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        # Empty text means "no answer".
        rows = [_blank_to_none(row) for row in data.pop('months', [])]
        data = _blank_to_none(data)
        declaration = declaration_update(user=request.user, declaration_id=declaration_id, data=data, months=rows)
        return assignment_workspace_response(request, declaration.assignment_id, status.HTTP_200_OK)


class DeclarationConfirmApi(APIView):
    """B-CMD-06: lock the complete draft; the previous confirmed version is superseded."""

    permission_classes = [Requires(Perm.COMPLIANCE_WRITE)]

    @extend_schema(operation_id='insurance_declarations_confirm', tags=TAGS, request=None,
                   responses={200: WORKSPACE, **ERRORS})
    def post(self, request, declaration_id):
        declaration = declaration_confirm(user=request.user, declaration_id=declaration_id)
        return assignment_workspace_response(request, declaration.assignment_id, status.HTTP_200_OK)


class DeclarationDocumentApi(APIView):
    """Form 02 filled from the data, as DOCX (proof of concept: generated on request, not stored)."""

    # The answers are compliance data (pension, reduced work capacity): compliance permission, not TRAINER_READ.
    permission_classes = [Requires(Perm.COMPLIANCE_READ)]

    @extend_schema(operation_id='insurance_declarations_document', tags=TAGS,
                   responses={(200, DOCX_MIME): OpenApiTypes.BINARY, 404: ErrorResponseSerializer,
                              401: ErrorResponseSerializer, 403: ErrorResponseSerializer})
    def get(self, request, declaration_id):
        declaration = declaration_get(user=request.user, declaration_id=declaration_id)
        if declaration is None:
            raise NotFound()
        content = docx_render(template_name=TEMPLATE_NAME,
                              context=declaration_document_context(declaration=declaration))
        document_download_record(user=request.user, resource=declaration, document_type='INSURANCE_DECLARATION',
                                 template_name=TEMPLATE_NAME)
        response = HttpResponse(content, content_type=DOCX_MIME)
        response['Content-Disposition'] = (
            f'attachment; filename="{declaration_document_filename(declaration=declaration)}"')
        return response


def _blank_to_none(values: dict) -> dict:
    return {key: (value or None) if isinstance(value, str) else value for key, value in values.items()}
