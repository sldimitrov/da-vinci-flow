"""Authentication endpoints (spec 08: /api/v1/auth/login, /logout, /me)."""
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.serializers import LoginRequestSerializer, MeSerializer
from core.selectors.me import get_me
from core.services import auth
from shared.api.exceptions import error_body
from shared.api.serializers import ErrorResponseSerializer

INVALID_CREDENTIALS = 'Invalid email or password.'


# CSRF is checked on login too, so another website can't sign a browser into
# an account it controls. The browser gets the CSRF cookie from GET /auth/me.
@method_decorator(csrf_protect, name='dispatch')
class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        operation_id='auth_login',
        tags=['auth'],
        auth=[],
        request=LoginRequestSerializer,
        responses={200: MeSerializer, 401: ErrorResponseSerializer, 422: ErrorResponseSerializer},
    )
    def post(self, request):
        data = LoginRequestSerializer(data=request.data)
        data.is_valid(raise_exception=True)

        result = auth.login(request, data.validated_data['email'], data.validated_data['password'])
        if not result.ok:
            return Response(error_body('INVALID_CREDENTIALS', INVALID_CREDENTIALS), status=status.HTTP_401_UNAUTHORIZED)
        return Response(MeSerializer(get_me(result.user)).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='auth_logout',
        tags=['auth'],
        request=None,
        responses={204: OpenApiResponse(description='Signed out'), 401: ErrorResponseSerializer},
    )
    def post(self, request):
        auth.logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


# Always sets the CSRF cookie, even when answering 401, so the login page can
# read it before posting the login form.
@method_decorator(ensure_csrf_cookie, name='dispatch')
class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id='auth_me',
        tags=['auth'],
        responses={200: MeSerializer, 401: ErrorResponseSerializer},
    )
    def get(self, request):
        return Response(MeSerializer(get_me(request.user)).data)
