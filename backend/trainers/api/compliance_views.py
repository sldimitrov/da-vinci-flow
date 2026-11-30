"""D1 / D6 for the accountant (UC-B9, decided 2026-11-05): the official NAP forms filled in as Excel."""
import datetime

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from documents.services.downloads import export_download_record
from documents.services.spreadsheet import XLSX_MIME
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer
from trainers.domain.choices import AssignmentStatus
from trainers.selectors.compliance_export import compliance_export_file, compliance_export_preview
from trainers.services.compliance import compliance_month_mark_reported

REPORT_TYPES = ['D1', 'D6']
MONTH_PATTERN = r'^\d{4}-(0[1-9]|1[0-2])$'


class ComplianceExportPreviewApi(APIView):
    """The fees a month's D1 / D6 will include (same selection as the export), without personal numbers."""

    permission_classes = [Requires(Perm.COMPLIANCE_READ)]

    class FilterSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'ComplianceExportPreviewFilter'

        month = serializers.RegexField(MONTH_PATTERN, help_text='YYYY-MM')

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'ComplianceExportPreview'

        class RowSerializer(serializers.Serializer):
            class Meta:
                ref_name = 'ComplianceExportPreviewRow'

            assignment_code = serializers.CharField()
            course_name = serializers.CharField()
            trainer_name = serializers.CharField()
            service_months = serializers.ListField(child=serializers.DateField(),
                                                   help_text='First day of each service month with income.')
            payment_date = serializers.DateField(help_text='Actual once marked paid, else planned.')
            contract_signed = serializers.BooleanField()
            calculation_version = serializers.IntegerField()
            assignment_status = serializers.ChoiceField(choices=AssignmentStatus.choices)
            is_forecast = serializers.BooleanField(help_text='Approved but not paid yet: not in the D1 / D6 files.')
            in_d1 = serializers.BooleanField(help_text='Has contributions, so it has a D1 and a share of D6; '
                                                       'false when no contributions are due (e.g. below the '
                                                       'minimum wage, self-insured).')

        rows = RowSerializer(many=True)
        d1_form_count = serializers.IntegerField(help_text='D1 forms in the file: paid fees, per person and month.')
        d6_column_count = serializers.IntegerField(help_text='D6 columns in the file: service months.')

    @extend_schema(operation_id='compliance_export_preview', tags=['compliance'], parameters=[FilterSerializer],
                   responses={200: OutputSerializer, 401: ErrorResponseSerializer, 403: ErrorResponseSerializer,
                              422: ErrorResponseSerializer})
    def get(self, request):
        filters = self.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        month = datetime.date.fromisoformat(f'{filters.validated_data["month"]}-01')

        preview = compliance_export_preview(user=request.user, month=month)
        return Response(self.OutputSerializer(preview).data)


class ComplianceMarkReportedApi(APIView):
    """After D1 / D6 are filed: every PAID fee of the month becomes REPORTED (ADR-0004). Repeating it marks 0."""

    permission_classes = [Requires(Perm.COMPLIANCE_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'ComplianceMarkReported'

        month = serializers.RegexField(MONTH_PATTERN, help_text='YYYY-MM')

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'ComplianceMarkReportedResult'

        marked_count = serializers.IntegerField()

    @extend_schema(operation_id='compliance_mark_reported', tags=['compliance'], request=InputSerializer,
                   responses={200: OutputSerializer, 401: ErrorResponseSerializer, 403: ErrorResponseSerializer,
                              422: ErrorResponseSerializer})
    def post(self, request):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        month = datetime.date.fromisoformat(f'{serializer.validated_data["month"]}-01')
        marked = compliance_month_mark_reported(user=request.user, month=month)
        return Response(self.OutputSerializer({'marked_count': marked}).data)


class ComplianceExportApi(APIView):
    """D1 or D6 for the fees paid in one month on the official form, as .xlsx, with a „Данни“ sheet of the
    source rows. D1 has the full ЕГН / ЛНЧ; every download is audited."""

    permission_classes = [Requires(Perm.COMPLIANCE_READ)]

    class FilterSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'ComplianceExportFilter'

        report_type = serializers.ChoiceField(choices=REPORT_TYPES)
        month = serializers.RegexField(MONTH_PATTERN, help_text='YYYY-MM')

    @extend_schema(operation_id='compliance_export', tags=['compliance'], parameters=[FilterSerializer],
                   responses={(200, XLSX_MIME): OpenApiTypes.BINARY, 401: ErrorResponseSerializer,
                              403: ErrorResponseSerializer, 409: ErrorResponseSerializer,
                              422: ErrorResponseSerializer})
    def get(self, request):
        filters = self.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        report_type = filters.validated_data['report_type']
        month_text = filters.validated_data['month']
        month = datetime.date.fromisoformat(f'{month_text}-01')

        file = compliance_export_file(user=request.user, report_type=report_type, month=month)
        export_download_record(user=request.user, export_type=f'COMPLIANCE_{report_type}',
                               filters=['month', 'report_type'], row_count=file.form_count)
        response = HttpResponse(file.content, content_type=XLSX_MIME)
        response['Content-Disposition'] = f'attachment; filename="{report_type}_{month_text}.xlsx"'
        return response
