from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.observability.context import get_request_id
from shared.services.health import OK, get_readiness


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]


class LiveView(HealthView):
    def get(self, request):
        return Response({'status': OK})


class ReadyView(HealthView):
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
