"""Home dashboard API (spec 12 §7.1; endpoint added to spec 08 on 2026-10-20)."""
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from dashboard.selectors.action_queues import action_queues_get
from shared.api.serializers import ErrorResponseSerializer


# Nested blocks of the response; DRF reads them straight from the selector's dataclasses.
class MoneySerializer(serializers.Serializer):
    class Meta:
        ref_name = 'DashboardMoney'

    currency = serializers.CharField()
    amount = serializers.DecimalField(max_digits=18, decimal_places=2, coerce_to_string=True)


class EnrollmentQueuesSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'DashboardEnrollmentQueues'

    overdue_count = serializers.IntegerField()
    overdue_amounts = MoneySerializer(many=True)
    draft_count = serializers.IntegerField()
    active_count = serializers.IntegerField()


class AssignmentQueuesSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'DashboardAssignmentQueues'

    to_activate_count = serializers.IntegerField()
    to_complete_count = serializers.IntegerField()
    to_accept_count = serializers.IntegerField()
    to_calculate_count = serializers.IntegerField()
    contract_to_prepare_count = serializers.IntegerField()
    contract_to_sign_count = serializers.IntegerField()
    active_count = serializers.IntegerField()


class CourseQueuesSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'DashboardCourseQueues'

    open_count = serializers.IntegerField()
    active_count = serializers.IntegerField()


class ActionQueuesApi(APIView):
    # Signed in is enough: each block is filled only for the areas the user may read.
    permission_classes = [IsAuthenticated]

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'HomeActionQueues'

        as_of = serializers.DateField()
        enrollments = EnrollmentQueuesSerializer(allow_null=True)
        assignments = AssignmentQueuesSerializer(allow_null=True)
        courses = CourseQueuesSerializer(allow_null=True)

    @extend_schema(operation_id='home_action_queues', tags=['home'],
                   responses={200: OutputSerializer, 401: ErrorResponseSerializer})
    def get(self, request):
        return Response(self.OutputSerializer(action_queues_get(user=request.user)).data)
