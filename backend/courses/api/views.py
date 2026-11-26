"""Course endpoints (spec 08 §7, plus the status commands decided 2026-10-09)."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from courses.api.serializers import (
    CourseActionSerializer,
    CourseCreateSerializer,
    CourseDetailSerializer,
    CourseSerializer,
)
from courses.domain.status_flow import TRANSITIONS, CourseStatus, allowed_actions
from courses.selectors.courses import SORT_FIELDS, get_course, list_courses
from courses.services.courses import change_status, create_course
from shared.api.pagination import StandardPagination
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}


def detail_data(course, user):
    return CourseDetailSerializer({
        **CourseSerializer(course).data,
        'notes': course.notes,
        'created_at': course.created_at,
        'updated_at': course.updated_at,
        'allowed_actions': allowed_actions(course.status, get_permission_codes(user)),
    }).data


class CourseListCreateView(APIView):
    def get_permissions(self):
        code = Perm.COURSE_WRITE if self.request.method == 'POST' else Perm.COURSE_READ
        return [Requires(code)()]

    @extend_schema(
        operation_id='courses_list',
        tags=['courses'],
        parameters=[
            OpenApiParameter('status', OpenApiTypes.STR, enum=CourseStatus.values),
            OpenApiParameter('search', OpenApiTypes.STR, description='Matches code or name'),
            OpenApiParameter('sort', OpenApiTypes.STR, description=f'One of {sorted(SORT_FIELDS)}; prefix - for descending'),
            OpenApiParameter('page', OpenApiTypes.INT),
            OpenApiParameter('page_size', OpenApiTypes.INT),
        ],
        responses={200: CourseSerializer(many=True), **ERRORS},
    )
    def get(self, request):
        courses = list_courses(
            request.user,
            status=request.query_params.get('status'),
            search=request.query_params.get('search'),
            sort=request.query_params.get('sort'),
        )
        paginator = StandardPagination()
        page = paginator.paginate_queryset(courses, request, view=self)
        return paginator.get_paginated_response(CourseSerializer(page, many=True).data)

    # The OpenAPI pagination wrapper only applies when the view declares it.
    pagination_class = StandardPagination

    @extend_schema(
        operation_id='courses_create',
        tags=['courses'],
        request=CourseCreateSerializer,
        responses={201: CourseDetailSerializer, 422: ErrorResponseSerializer, **ERRORS},
    )
    def post(self, request):
        data = CourseCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        course = create_course(user=request.user, **data.validated_data)
        return Response(detail_data(course, request.user), status=status.HTTP_201_CREATED)


class CourseDetailView(APIView):
    permission_classes = [Requires(Perm.COURSE_READ)]

    @extend_schema(
        operation_id='courses_retrieve',
        tags=['courses'],
        responses={200: CourseDetailSerializer, 404: ErrorResponseSerializer, **ERRORS},
    )
    def get(self, request, course_id):
        course = get_course(request.user, course_id)
        if course is None:
            raise NotFound()
        return Response(detail_data(course, request.user))


class _CourseActionView(APIView):
    """POST /courses/{id}/<action>. Subclasses set `action`."""

    action = None

    def get_permissions(self):
        return [Requires(TRANSITIONS[self.action].permission)()]

    def post(self, request, course_id):
        data = CourseActionSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        course = change_status(
            user=request.user, course_id=course_id, action=self.action, reason=data.validated_data.get('reason'),
        )
        return Response(detail_data(course, request.user))


def _action_view(action, summary):
    # A fresh function per action: extend_schema annotates the function object
    # itself, so sharing one would give every endpoint the same OpenAPI entry.
    def post(self, request, course_id):
        return _CourseActionView.post(self, request, course_id)

    post = extend_schema(
        operation_id=f'courses_{action}',
        tags=['courses'],
        summary=summary,
        request=CourseActionSerializer,
        responses={200: CourseDetailSerializer, 404: ErrorResponseSerializer, 409: ErrorResponseSerializer,
                   422: ErrorResponseSerializer, **ERRORS},
    )(post)
    return type(f'Course{action.title()}View', (_CourseActionView,), {'action': action, 'post': post})


CourseOpenView = _action_view('open', 'DRAFT → OPEN')
CourseStartView = _action_view('start', 'OPEN → ACTIVE')
CourseCompleteView = _action_view('complete', 'ACTIVE → COMPLETED')
CourseCancelView = _action_view('cancel', 'DRAFT/OPEN → CANCELLED (reason required)')
CourseArchiveView = _action_view('archive', 'COMPLETED/CANCELLED → ARCHIVED')
