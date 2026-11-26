"""The signed-in user's company and its document settings (added to spec 08 on 2026-10-24)."""
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from core.services.company import company_update
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer

TAGS = ['company']


class CompanyDetailApi(APIView):
    # Any signed-in user may see their own company; changing it needs SETTINGS_WRITE.
    permission_classes = [IsAuthenticated]

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'CompanyDetail'

        id = serializers.UUIDField()
        legal_name = serializers.CharField()
        eik = serializers.CharField()
        registered_address = serializers.CharField()
        default_currency = serializers.CharField()
        representative_name = serializers.CharField(allow_null=True)
        representative_title = serializers.CharField(allow_null=True)
        signing_place = serializers.CharField(allow_null=True)
        notification_email = serializers.EmailField(allow_null=True)
        # The trainers' part of a course's received revenue, in percent (ADR-0002).
        trainer_fee_percent = serializers.DecimalField(max_digits=5, decimal_places=2, coerce_to_string=True)
        can_update = serializers.SerializerMethodField()

        def get_can_update(self, company) -> bool:
            return Perm.SETTINGS_WRITE in self.context['permission_codes']

    @extend_schema(operation_id='company_retrieve', tags=TAGS, responses={200: OutputSerializer,
                                                                          401: ErrorResponseSerializer})
    def get(self, request):
        return Response(company_data(request.user.company, user=request.user))


class CompanyUpdateApi(APIView):
    permission_classes = [Requires(Perm.SETTINGS_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'CompanyUpdate'

        representative_name = serializers.CharField(max_length=255, required=False, allow_blank=True)
        representative_title = serializers.CharField(max_length=100, required=False, allow_blank=True)
        signing_place = serializers.CharField(max_length=100, required=False, allow_blank=True)
        notification_email = serializers.EmailField(required=False, allow_blank=True)
        trainer_fee_percent = serializers.DecimalField(max_digits=5, decimal_places=2, min_value=0, max_value=100,
                                                       required=False)

    @extend_schema(operation_id='company_partial_update', tags=TAGS, request=InputSerializer,
                   responses={200: CompanyDetailApi.OutputSerializer, 401: ErrorResponseSerializer,
                              403: ErrorResponseSerializer, 422: ErrorResponseSerializer})
    def patch(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        company = company_update(user=request.user, data=serializer.validated_data)
        return Response(company_data(company, user=request.user))


def company_data(company, *, user) -> dict:
    return CompanyDetailApi.OutputSerializer(company, context={'permission_codes': get_permission_codes(user)}).data
