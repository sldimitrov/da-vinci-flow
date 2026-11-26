from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.api.exceptions import error_body
from shared.api.serializers import ErrorResponseSerializer, LiveResponseSerializer, ReadyResponseSerializer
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
            error_body('SERVICE_NOT_READY', 'The API is not ready to serve requests.', details={'checks': checks}),
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
