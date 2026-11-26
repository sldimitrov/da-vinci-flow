"""Participant list export (added 2026-10-30; decided at the 2026-10-29 meeting)."""
from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from core.rbac import Perm
from documents.services.downloads import export_download_record
from documents.services.spreadsheet import XLSX_MIME, xlsx_render
from participants.domain.choices import ParticipantStatus
from participants.selectors.participant_export import COLUMNS, participant_export_rows
from participants.selectors.participants import list_participants
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer
from shared.domain.dates import business_today


class ParticipantExportApi(APIView):
    """The filtered participants list as .xlsx: same filters as the list, all rows."""

    permission_classes = [Requires(Perm.PARTICIPANT_READ)]

    class FilterSerializer(serializers.Serializer):
        search = serializers.CharField(required=False, allow_blank=True, max_length=100,
                                       help_text='Name, code, email or phone')
        status = serializers.ChoiceField(choices=ParticipantStatus.choices, required=False)

    @extend_schema(operation_id='participants_export', tags=['participants'], parameters=[FilterSerializer],
                   responses={(200, XLSX_MIME): OpenApiTypes.BINARY, 401: ErrorResponseSerializer,
                              403: ErrorResponseSerializer, 422: ErrorResponseSerializer})
    def get(self, request):
        filters = self.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        participants = list_participants(request.user, **filters.validated_data)
        rows = participant_export_rows(participants=participants)
        content = xlsx_render(sheet_title='Курсисти', columns=COLUMNS, rows=rows)
        used = [name for name, value in filters.validated_data.items() if value]
        export_download_record(user=request.user, export_type='PARTICIPANTS', filters=used, row_count=len(rows))
        response = HttpResponse(content, content_type=XLSX_MIME)
        response['Content-Disposition'] = f'attachment; filename="PARTICIPANTS_{business_today().isoformat()}.xlsx"'
        return response
