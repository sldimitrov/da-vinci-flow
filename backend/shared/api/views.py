from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.api.serializers import ErrorResponseSerializer, LiveResponseSerializer, ReadyResponseSerializer
from shared.observability.context import get_request_id
from shared.services.health import OK, get_readiness


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class LiveView(HealthView):
    @extend_schema(operation_id='health_live', tags=['health'], auth=[], responses={200: LiveResponseSerializer})
    def get(self, request):
        return Response({'status': OK})


class ReadyView(HealthView):
    @extend_schema(
        operation_id='health_ready',
        tags=['health'],
        auth=[],
        responses={200: ReadyResponseSerializer, 503: ErrorResponseSerializer},
    )
    def get(self, request):
        is_ready, checks = get_readiness()
        if is_ready:
            return Response({'status': OK, 'checks': checks})

        return Response(
            {
                'error': {
                    'code': 'SERVICE_NOT_READY',
                    'message': 'The API is not ready to serve requests.',
                    'details': {'checks': checks},
                    'field_errors': [],
                    'request_id': get_request_id(),
                }
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
