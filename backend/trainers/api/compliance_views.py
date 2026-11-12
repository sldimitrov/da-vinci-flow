"""D1 / D6 for the accountant (UC-B9, decided 2026-11-05): the official NAP forms filled in as Excel."""
import datetime

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from core.rbac import Perm
from documents.services.downloads import export_download_record
from documents.services.spreadsheet import XLSX_MIME
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer
from trainers.selectors.compliance_export import compliance_export_file

REPORT_TYPES = ['D1', 'D6']


class ComplianceExportApi(APIView):
    """D1 or D6 for one month (by planned payment date) on the official form, as .xlsx, with a „Данни“
    sheet of the source rows. D1 has the full ЕГН / ЛНЧ; every download is audited."""

    permission_classes = [Requires(Perm.COMPLIANCE_READ)]

    class FilterSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'ComplianceExportFilter'

        report_type = serializers.ChoiceField(choices=REPORT_TYPES)
        month = serializers.RegexField(r'^\d{4}-(0[1-9]|1[0-2])$', help_text='YYYY-MM')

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
