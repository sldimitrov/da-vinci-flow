from django.test import TestCase, override_settings
from django.urls import path
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm, RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from shared.api.permissions import Requires


class CourseWriteView(APIView):
    permission_classes = [Requires(Perm.COURSE_WRITE)]

    def get(self, request):
        return Response({'ok': True})


class ApproveCalculationView(APIView):
    permission_classes = [Requires(Perm.CALCULATION_APPROVE)]

    def get(self, request):
        return Response({'ok': True})


urlpatterns = [
    path('course-write', CourseWriteView.as_view()),
    path('approve-calculation', ApproveCalculationView.as_view()),
]


@override_settings(ROOT_URLCONF=__name__)
class RequiresTests(TestCase):
    def test_not_signed_in_is_401_with_error_object(self):
        response = self.client.get('/course-write')

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()['error']['code'], 'UNAUTHENTICATED')

    def test_signed_in_without_permission_is_403(self):
        self.client.force_login(make_user())

        response = self.client.get('/course-write')

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['error']['code'], 'FORBIDDEN')

    def test_signed_in_with_permission_is_allowed(self):
        user = make_user()
        assign_roles(user, [RoleCode.ADMIN])
        self.client.force_login(user)

        self.assertEqual(self.client.get('/course-write').status_code, 200)

    def test_admin_alone_cannot_approve_calculations(self):
        user = make_user()
        assign_roles(user, [RoleCode.ADMIN])
        self.client.force_login(user)

        self.assertEqual(self.client.get('/approve-calculation').status_code, 403)

    def test_requires_at_least_one_code(self):
        with self.assertRaises(ValueError):
            Requires()


@override_settings(ROOT_URLCONF=__name__)
class PermissionDeniedAuditTests(TestCase):
    def test_denial_of_a_signed_in_user_is_audited(self):
        from audit.models import AuditEvent

        user = make_user()
        self.client.force_login(user)

        self.client.get('/course-write')

        event = AuditEvent.objects.get()
        self.assertEqual(event.action, 'PERMISSION_DENIED')
        self.assertEqual(event.actor_id, user.id)
        self.assertEqual(event.metadata_json, {'method': 'GET', 'route': '/course-write', 'reason': 'missing_permission'})

    def test_anonymous_requests_are_not_audited(self):
        from audit.models import AuditEvent

        self.client.get('/course-write')

        self.assertFalse(AuditEvent.objects.exists())
