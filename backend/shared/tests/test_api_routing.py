from django.test import SimpleTestCase, override_settings
from django.urls import path
from drf_spectacular.generators import SchemaGenerator
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.api.pagination import StandardPagination
from shared.api.routing import method_router


class ThingListApi(APIView):
    permission_classes = [AllowAny]
    pagination_class = StandardPagination

    def get(self, request):
        return Response({'api': 'list'})


class ThingCreateApi(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        return Response({'api': 'create'}, status=201)


urlpatterns = [path('things', method_router(get=ThingListApi, post=ThingCreateApi))]


@override_settings(ROOT_URLCONF=__name__)
class MethodRouterTests(SimpleTestCase):
    def test_each_method_reaches_its_own_api(self):
        self.assertEqual(self.client.get('/things').json(), {'api': 'list'})
        self.assertEqual(self.client.post('/things').status_code, 201)

    def test_other_methods_go_through_drf_like_any_view(self):
        # As in any APIView, authentication runs before the method check, so a
        # signed-out caller gets 401 (signed in it is 405, see the trainer API tests).
        response = self.client.delete('/things')

        self.assertEqual((response.status_code, response.json()['error']['code']), (401, 'UNAUTHENTICATED'))

    def test_openapi_sees_both_operations(self):
        schema = SchemaGenerator(patterns=urlpatterns).get_schema(request=None, public=True)

        self.assertEqual(set(schema['paths']['/things']), {'get', 'post'})
