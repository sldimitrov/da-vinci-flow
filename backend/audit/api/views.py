"""GET /audit-events: the audit trail, read-only (spec 08, spec 12 §11.3). The stored values are already
allowlisted (no ЕГН / IBAN / secrets, see audit.services.record), so they are returned as they are."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import serializers
from rest_framework.views import APIView

from audit.selectors.audit_events import audit_event_list
from core.rbac import Perm
from shared.api.pagination import StandardPagination, get_paginated_response
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer


class AuditEventListApi(APIView):
    permission_classes = [Requires(Perm.AUDIT_READ)]
    pagination_class = StandardPagination

    class FilterSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'AuditEventFilter'

        action = serializers.CharField(required=False, help_text='One action code, or several separated by commas.')
        resource_type = serializers.CharField(required=False)
        resource_id = serializers.UUIDField(required=False)
        actor_id = serializers.UUIDField(required=False)
        date_from = serializers.DateField(required=False)
        date_to = serializers.DateField(required=False)

        def validate(self, attrs):
            if attrs.get('date_from') and attrs.get('date_to') and attrs['date_to'] < attrs['date_from']:
                raise serializers.ValidationError({'date_to': 'Must not be before date_from.'})
            if attrs.get('action'):
                attrs['actions'] = [code.strip().upper() for code in attrs.pop('action').split(',') if code.strip()]
            return attrs

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'AuditEventListItem'

        id = serializers.UUIDField()
        occurred_at = serializers.DateTimeField()
        actor_type = serializers.CharField()
        actor_id = serializers.UUIDField(allow_null=True)
        actor_name = serializers.CharField(allow_null=True)
        action = serializers.CharField()
        resource_type = serializers.CharField()
        resource_id = serializers.UUIDField()
        request_id = serializers.CharField(allow_null=True)
        before_json = serializers.JSONField(allow_null=True)
        after_json = serializers.JSONField(allow_null=True)
        metadata_json = serializers.JSONField()

    @extend_schema(operation_id='audit_events_list', tags=['audit'], parameters=[
        FilterSerializer,
        OpenApiParameter('page', OpenApiTypes.INT), OpenApiParameter('page_size', OpenApiTypes.INT),
    ], responses={200: OutputSerializer(many=True), 401: ErrorResponseSerializer, 403: ErrorResponseSerializer,
                  422: ErrorResponseSerializer})
    def get(self, request):
        filters = self.FilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        events = audit_event_list(user=request.user, filters=filters.validated_data)
        return get_paginated_response(serializer_class=self.OutputSerializer, queryset=events,
                                      request=request, view=self)
