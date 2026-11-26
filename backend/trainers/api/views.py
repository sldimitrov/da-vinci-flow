"""Trainer APIs (spec 08 §8): one class per operation, each with its own serializers."""
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_field
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from documents.services.downloads import export_download_record
from documents.services.spreadsheet import XLSX_MIME, xlsx_render
from shared.api.pagination import StandardPagination, get_paginated_response
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer
from shared.domain.dates import business_today
from trainers.domain.actions import trainer_allowed_actions
from trainers.domain.choices import TrainerStatus
from trainers.domain.identity import PersonalIdType, mask_iban, mask_personal_id
from trainers.selectors.trainers import (
    IDENTITY_FIELDS,
    SORT_FIELDS,
    trainer_get,
    trainer_list,
    trainer_missing_identity,
)
from trainers.selectors.trainer_export import COLUMNS as EXPORT_COLUMNS
from trainers.selectors.trainer_export import trainer_export_rows
from trainers.services.trainers import trainer_create, trainer_update

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}
TAGS = ['trainers']


class TrainerListApi(APIView):
    permission_classes = [Requires(Perm.TRAINER_READ)]
    pagination_class = StandardPagination

    class FilterSerializer(serializers.Serializer):
        q = serializers.CharField(required=False, allow_blank=True, max_length=100)
        status = serializers.ChoiceField(choices=TrainerStatus.choices, required=False)
        sort = serializers.ChoiceField(choices=sorted(SORT_FIELDS | {f'-{f}' for f in SORT_FIELDS}), required=False)

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerListItem'  # OpenAPI component name

        id = serializers.UUIDField()
        code = serializers.CharField()
        full_name = serializers.CharField()
        email = serializers.EmailField(allow_null=True)
        phone = serializers.CharField(allow_null=True)
        status = serializers.ChoiceField(choices=TrainerStatus.choices)

    @extend_schema(operation_id='trainers_list', tags=TAGS, parameters=[
        FilterSerializer,
        OpenApiParameter('page', OpenApiTypes.INT), OpenApiParameter('page_size', OpenApiTypes.INT),
    ], responses={200: OutputSerializer(many=True), 422: ErrorResponseSerializer, **ERRORS})
    def get(self, request):
        filters = self.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        trainers = trainer_list(user=request.user, filters=filters.validated_data)
        return get_paginated_response(serializer_class=self.OutputSerializer, queryset=trainers,
                                      request=request, view=self)


class TrainerExportApi(APIView):
    """The filtered trainers list as .xlsx: same filters as the list, all rows, identifiers masked."""

    permission_classes = [Requires(Perm.TRAINER_READ)]

    @extend_schema(operation_id='trainers_export', tags=TAGS, parameters=[TrainerListApi.FilterSerializer],
                   responses={(200, XLSX_MIME): OpenApiTypes.BINARY, 422: ErrorResponseSerializer, **ERRORS})
    def get(self, request):
        filters = TrainerListApi.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        rows = trainer_export_rows(trainers=trainer_list(user=request.user, filters=filters.validated_data))
        content = xlsx_render(sheet_title='Обучители', columns=EXPORT_COLUMNS, rows=rows)
        used = [name for name, value in filters.validated_data.items() if value]
        export_download_record(user=request.user, export_type='TRAINERS', filters=used, row_count=len(rows))
        response = HttpResponse(content, content_type=XLSX_MIME)
        response['Content-Disposition'] = f'attachment; filename="TRAINERS_{business_today().isoformat()}.xlsx"'
        return response


class TrainerDetailApi(APIView):
    permission_classes = [Requires(Perm.TRAINER_READ)]

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerDetail'  # OpenAPI component name

        id = serializers.UUIDField()
        code = serializers.CharField()
        first_name = serializers.CharField()
        middle_name = serializers.CharField(allow_null=True)
        last_name = serializers.CharField()
        full_name = serializers.CharField()
        address = serializers.CharField()
        email = serializers.EmailField(allow_null=True)
        phone = serializers.CharField(allow_null=True)
        status = serializers.ChoiceField(choices=TrainerStatus.choices)
        # RESTRICTED (spec 09): only ever masked here; full values appear only on generated documents.
        personal_id_type = serializers.ChoiceField(choices=PersonalIdType.choices, allow_null=True)
        personal_id_masked = serializers.SerializerMethodField()
        payout_iban_masked = serializers.SerializerMethodField()
        # Still to fill in (trainers created before ЕГН/IBAN became required); blocks the contract.
        missing_identity = serializers.SerializerMethodField()
        # Entered only for an ЛНЧ (an ЕГН holds the birth date); needed for the pension rates.
        birth_date = serializers.DateField(allow_null=True)
        created_at = serializers.DateTimeField()
        updated_at = serializers.DateTimeField(allow_null=True)
        lock_version = serializers.IntegerField()
        allowed_actions = serializers.SerializerMethodField()

        @extend_schema_field(serializers.CharField(allow_null=True))
        def get_personal_id_masked(self, trainer) -> str | None:
            return mask_personal_id(trainer.personal_id)

        @extend_schema_field(serializers.CharField(allow_null=True))
        def get_payout_iban_masked(self, trainer) -> str | None:
            return mask_iban(trainer.payout_iban)

        @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=IDENTITY_FIELDS)))
        def get_missing_identity(self, trainer) -> list[str]:
            return trainer_missing_identity(trainer=trainer)

        @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=['update'])))
        def get_allowed_actions(self, trainer):
            return trainer_allowed_actions(status=trainer.status, permission_codes=self.context['permission_codes'])

    @extend_schema(operation_id='trainers_retrieve', tags=TAGS,
                   responses={200: OutputSerializer, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, trainer_id):
        trainer = trainer_get(user=request.user, trainer_id=trainer_id)
        if trainer is None:
            raise NotFound()
        return Response(trainer_detail_data(trainer, user=request.user))


class TrainerCreateApi(APIView):
    permission_classes = [Requires(Perm.TRAINER_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerCreate'  # OpenAPI component name

        first_name = serializers.CharField(max_length=100)
        middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
        last_name = serializers.CharField(max_length=100)
        address = serializers.CharField()
        email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
        phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)
        # Validated (checksums, duplicates) by the service; never returned in full.
        personal_id_type = serializers.ChoiceField(choices=PersonalIdType.choices)
        personal_id = serializers.CharField(max_length=20)
        payout_iban = serializers.CharField(max_length=42)
        birth_date = serializers.DateField(required=False, allow_null=True)  # for an ЛНЧ

    @extend_schema(operation_id='trainers_create', tags=TAGS, request=InputSerializer,
                   responses={201: TrainerDetailApi.OutputSerializer, 422: ErrorResponseSerializer, **ERRORS})
    def post(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        trainer = trainer_create(user=request.user, **serializer.validated_data)
        return Response(trainer_detail_data(trainer, user=request.user), status=status.HTTP_201_CREATED)


class TrainerUpdateApi(APIView):
    permission_classes = [Requires(Perm.TRAINER_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'TrainerUpdate'  # OpenAPI component name

        # Every field is optional: only what is sent is changed.
        first_name = serializers.CharField(max_length=100, required=False)
        middle_name = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
        last_name = serializers.CharField(max_length=100, required=False)
        address = serializers.CharField(required=False)
        email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
        phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)
        # Send only to change them; empty keeps the stored value.
        personal_id_type = serializers.ChoiceField(choices=PersonalIdType.choices, required=False)
        personal_id = serializers.CharField(max_length=20, required=False, allow_blank=True)
        payout_iban = serializers.CharField(max_length=42, required=False, allow_blank=True)
        birth_date = serializers.DateField(required=False, allow_null=True)  # for an ЛНЧ

    @extend_schema(operation_id='trainers_partial_update', tags=TAGS, request=InputSerializer,
                   responses={200: TrainerDetailApi.OutputSerializer, 404: ErrorResponseSerializer,
                              422: ErrorResponseSerializer, **ERRORS})
    def patch(self, request, trainer_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        trainer = trainer_update(user=request.user, trainer_id=trainer_id, data=serializer.validated_data)
        return Response(trainer_detail_data(trainer, user=request.user))


def trainer_detail_data(trainer, *, user) -> dict:
    """The trainer detail payload, shared by detail, create and update (same contract)."""
    return TrainerDetailApi.OutputSerializer(
        trainer, context={'permission_codes': get_permission_codes(user)},
    ).data
