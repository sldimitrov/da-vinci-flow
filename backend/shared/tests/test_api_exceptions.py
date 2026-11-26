from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django.test import TestCase, override_settings
from django.urls import path
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class _Address(serializers.Serializer):
    city = serializers.CharField()


class _Input(serializers.Serializer):
    name = serializers.CharField(max_length=5)
    address = _Address()


class ValidateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        _Input(data=request.data).is_valid(raise_exception=True)
        return Response({'ok': True})


class MissingView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise Http404


class BrokenView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        raise RuntimeError('database password is hunter2')


class ModelValidationView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        # What a service's full_clean() raises.
        raise DjangoValidationError({'address': ['This field cannot be blank.']})


urlpatterns = [
    path('validate', ValidateView.as_view()),
    path('model-validation', ModelValidationView.as_view()),
    path('missing', MissingView.as_view()),
    path('broken', BrokenView.as_view()),
]


@override_settings(ROOT_URLCONF=__name__)
class ErrorFormatTests(TestCase):
    """Every API error uses the spec 06 §6.2 error object."""

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        error = response.json()['error']
        self.assertEqual(error['code'], code)
        self.assertEqual(set(error), {'code', 'message', 'details', 'field_errors', 'request_id'})
        self.assertEqual(error['request_id'], response['X-Request-ID'])
        return error

    def test_validation_errors_are_422_with_field_errors(self):
        response = self.client.post('/validate', {'name': 'too long', 'address': {}}, content_type='application/json')

        error = self.assert_error(response, 422, 'VALIDATION_FAILED')
        fields = {(e['field'], e['code']) for e in error['field_errors']}
        self.assertEqual(fields, {('name', 'max_length'), ('address.city', 'required')})

    def test_django_validation_errors_are_422_too(self):
        error = self.assert_error(self.client.post('/model-validation'), 422, 'VALIDATION_FAILED')

        self.assertEqual([e['field'] for e in error['field_errors']], ['address'])

    def test_malformed_json_is_400(self):
        response = self.client.post('/validate', '{not json', content_type='application/json')

        self.assert_error(response, 400, 'MALFORMED_REQUEST')

    def test_not_found_is_404(self):
        self.assert_error(self.client.get('/missing'), 404, 'NOT_FOUND')

    def test_unexpected_errors_are_500_without_details(self):
        with self.assertLogs('shared.api.exceptions', level='ERROR'):
            response = self.client.get('/broken')

        self.assert_error(response, 500, 'INTERNAL_ERROR')
        self.assertNotIn('hunter2', response.content.decode())
