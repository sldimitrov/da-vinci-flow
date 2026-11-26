"""Process A endpoints (spec 08 §8; list endpoints added 2026-10-11)."""
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from participants.api.serializers import (
    ConfirmPaymentsSerializer,
    EnrollmentCreateSerializer,
    EnrollmentDetailSerializer,
    EnrollmentFilterSerializer,
    EnrollmentPaymentPlanSerializer,
    EnrollmentPriceSerializer,
    EnrollmentSerializer,
    ParticipantCreateSerializer,
    ParticipantSerializer,
    PayerCreateSerializer,
    PayerSerializer,
    ReversePaymentSerializer,
)
from participants.domain.choices import EnrollmentStatus, ParticipantStatus
from participants.domain.payments import InstallmentState, close_blockers
from participants.selectors.enrollments import (
    blockers_for,
    get_enrollment,
    get_payments,
    get_plan,
    list_enrollments,
)
from participants.selectors.participants import get_participant, get_payer, list_participants, list_payers
from participants.services import enrollments as enrollment_service
from participants.services import payments as payment_service
from participants.services.participants import create_participant, create_payer
from shared.api.pagination import StandardPagination
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer

ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}
DETAIL_ERRORS = {**ERRORS, 404: ErrorResponseSerializer, 409: ErrorResponseSerializer, 422: ErrorResponseSerializer}
PAGING = [OpenApiParameter('page', OpenApiTypes.INT), OpenApiParameter('page_size', OpenApiTypes.INT)]


class ReadWriteView(APIView):
    """GET needs PARTICIPANT_READ, everything else PARTICIPANT_WRITE."""

    pagination_class = StandardPagination

    def get_permissions(self):
        code = Perm.PARTICIPANT_READ if self.request.method == 'GET' else Perm.PARTICIPANT_WRITE
        return [Requires(code)()]

    def paginate(self, request, queryset, serializer_class):
        paginator = StandardPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        return paginator.get_paginated_response(serializer_class(page, many=True).data)


# ---------------------------------------------------------------- participants

class ParticipantListCreateView(ReadWriteView):
    @extend_schema(operation_id='participants_list', tags=['participants'], parameters=[
        OpenApiParameter('search', OpenApiTypes.STR, description='Name, code, email or phone'),
        OpenApiParameter('status', OpenApiTypes.STR, enum=ParticipantStatus.values), *PAGING,
    ], responses={200: ParticipantSerializer(many=True), **ERRORS})
    def get(self, request):
        participants = list_participants(request.user, search=request.query_params.get('search'),
                                         status=request.query_params.get('status'))
        return self.paginate(request, participants, ParticipantSerializer)

    @extend_schema(operation_id='participants_create', tags=['participants'], request=ParticipantCreateSerializer,
                   responses={201: ParticipantSerializer, 422: ErrorResponseSerializer, **ERRORS})
    def post(self, request):
        data = ParticipantCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        participant = create_participant(user=request.user, **data.validated_data)
        return Response(ParticipantSerializer(participant).data, status=status.HTTP_201_CREATED)


class ParticipantDetailView(ReadWriteView):
    @extend_schema(operation_id='participants_retrieve', tags=['participants'],
                   responses={200: ParticipantSerializer, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, participant_id):
        participant = get_participant(request.user, participant_id)
        if participant is None:
            raise NotFound()
        return Response(ParticipantSerializer(participant).data)


# ---------------------------------------------------------------- payers

class PayerListCreateView(ReadWriteView):
    @extend_schema(operation_id='payers_list', tags=['payers'], parameters=[
        OpenApiParameter('search', OpenApiTypes.STR), *PAGING,
    ], responses={200: PayerSerializer(many=True), **ERRORS})
    def get(self, request):
        return self.paginate(request, list_payers(request.user, search=request.query_params.get('search')),
                             PayerSerializer)

    @extend_schema(operation_id='payers_create', tags=['payers'], request=PayerCreateSerializer,
                   responses={201: PayerSerializer, 422: ErrorResponseSerializer, **ERRORS})
    def post(self, request):
        data = PayerCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        payer = create_payer(user=request.user, **data.validated_data)
        return Response(PayerSerializer(payer).data, status=status.HTTP_201_CREATED)


class PayerDetailView(ReadWriteView):
    @extend_schema(operation_id='payers_retrieve', tags=['payers'],
                   responses={200: PayerSerializer, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, payer_id):
        payer = get_payer(request.user, payer_id)
        if payer is None:
            raise NotFound()
        return Response(PayerSerializer(payer).data)


# ---------------------------------------------------------------- enrollments

def enrollment_detail(enrollment, user):
    plan = get_plan(enrollment)
    payments = get_payments(enrollment)
    blockers = blockers_for(enrollment)
    codes = get_permission_codes(user)
    actions = []
    if Perm.PARTICIPANT_WRITE in codes and enrollment.status == EnrollmentStatus.DRAFT:
        actions.append('set_price')
        if enrollment.agreed_price is not None:
            actions.append('set_payment_plan')
        if not blockers:
            actions.append('activate')
    if enrollment.status == EnrollmentStatus.ACTIVE:
        states = {s.state for s in payments.installments}
        if Perm.PAYMENT_ALLOCATE in codes and states - {InstallmentState.PAID}:
            actions.append('confirm_payment')
        if Perm.PAYMENT_ALLOCATE in codes and InstallmentState.PAID in states:
            actions.append('reverse_payment')
        if Perm.PARTICIPANT_WRITE in codes and payments.fully_paid:
            actions.append('close')
    return EnrollmentDetailSerializer({
        **_enrollment_row(enrollment, payments),
        'list_price_snapshot': enrollment.list_price_snapshot,
        'discount_amount': enrollment.discount_amount,
        'invoice_requested': enrollment.invoice_requested,
        'payment_plan': None if plan is None else {
            'plan_type': plan.plan_type, 'total_amount': plan.total_amount, 'currency': plan.currency,
            'installments': [
                {'sequence_no': s.installment.sequence_no, 'due_date': s.installment.due_date,
                 'amount': s.installment.amount, 'description': None, 'state': s.state,
                 'paid_on': s.paid_on, 'allocation_id': s.allocation_id}
                for s in payments.installments
            ],
        },
        'allowed_actions': actions,
        'activation_blockers': blockers,
        'close_blockers': close_blockers(enrollment.status, payments),
    }).data


def _enrollment_row(enrollment, payments=None):
    payments = payments or get_payments(enrollment)
    return {
        'id': enrollment.id, 'code': enrollment.code, 'course': enrollment.course,
        'participant': enrollment.participant, 'payer_mode': enrollment.payer_mode, 'payer': enrollment.payer,
        'agreed_price': enrollment.agreed_price, 'currency': enrollment.currency, 'status': enrollment.status,
        'paid': payments.paid, 'outstanding': payments.outstanding, 'overdue': payments.overdue,
        'payment_status': payments.status,
    }


class EnrollmentListCreateView(ReadWriteView):
    @extend_schema(operation_id='enrollments_list', tags=['enrollments'], parameters=[
        OpenApiParameter('course_id', OpenApiTypes.UUID), OpenApiParameter('participant_id', OpenApiTypes.UUID),
        OpenApiParameter('status', OpenApiTypes.STR, enum=EnrollmentStatus.values),
        OpenApiParameter('q', OpenApiTypes.STR, description='Enrollment code, participant name/code, course code/name'),
        OpenApiParameter('payment_status', OpenApiTypes.STR, enum=['UNPAID', 'PARTIAL', 'PAID']),
        OpenApiParameter('overdue', OpenApiTypes.BOOL, description='Only enrollments with (true) or without (false) overdue installments'),
        *PAGING,
    ], responses={200: EnrollmentSerializer(many=True), 422: ErrorResponseSerializer, **ERRORS})
    def get(self, request):
        filters = EnrollmentFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        enrollments = list_enrollments(request.user, **filters.validated_data)
        paginator = StandardPagination()
        page = paginator.paginate_queryset(enrollments, request, view=self)
        return paginator.get_paginated_response(EnrollmentSerializer([_enrollment_row(e) for e in page], many=True).data)

    @extend_schema(operation_id='enrollments_create', tags=['enrollments'], request=EnrollmentCreateSerializer,
                   responses={201: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request):
        data = EnrollmentCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        enrollment = enrollment_service.create_enrollment(user=request.user, **data.validated_data)
        return Response(enrollment_detail(enrollment, request.user), status=status.HTTP_201_CREATED)


class EnrollmentDetailView(ReadWriteView):
    @extend_schema(operation_id='enrollments_retrieve', tags=['enrollments'],
                   responses={200: EnrollmentDetailSerializer, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, enrollment_id):
        enrollment = get_enrollment(request.user, enrollment_id)
        if enrollment is None:
            raise NotFound()
        return Response(enrollment_detail(enrollment, request.user))


class EnrollmentPriceView(ReadWriteView):
    @extend_schema(operation_id='enrollments_set_price', tags=['enrollments'], request=EnrollmentPriceSerializer,
                   responses={200: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request, enrollment_id):
        data = EnrollmentPriceSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        enrollment = enrollment_service.set_price(user=request.user, enrollment_id=enrollment_id,
                                                  **data.validated_data)
        return Response(enrollment_detail(enrollment, request.user))


class EnrollmentPaymentPlanView(ReadWriteView):
    @extend_schema(operation_id='enrollments_set_payment_plan', tags=['enrollments'],
                   request=EnrollmentPaymentPlanSerializer,
                   responses={201: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request, enrollment_id):
        data = EnrollmentPaymentPlanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        enrollment = enrollment_service.set_payment_plan(user=request.user, enrollment_id=enrollment_id,
                                                         **data.validated_data)
        return Response(enrollment_detail(enrollment, request.user), status=status.HTTP_201_CREATED)


class EnrollmentActivateView(ReadWriteView):
    @extend_schema(operation_id='enrollments_activate', tags=['enrollments'], request=None,
                   responses={200: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request, enrollment_id):
        enrollment = enrollment_service.activate(user=request.user, enrollment_id=enrollment_id)
        return Response(enrollment_detail(enrollment, request.user))


# ---------------------------------------------------------------- payments (MVP: confirmed by hand)

class EnrollmentPaymentsView(APIView):
    permission_classes = [Requires(Perm.PAYMENT_ALLOCATE)]

    @extend_schema(operation_id='enrollments_confirm_payments', tags=['enrollments'],
                   request=ConfirmPaymentsSerializer, responses={201: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request, enrollment_id):
        data = ConfirmPaymentsSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        enrollment = payment_service.confirm_payments(
            user=request.user, enrollment_id=enrollment_id, sequence_numbers=data.validated_data['installments'],
            received_on=data.validated_data.get('received_on'),
        )
        return Response(enrollment_detail(get_enrollment(request.user, enrollment.id), request.user),
                        status=status.HTTP_201_CREATED)


class PaymentAllocationReverseView(APIView):
    permission_classes = [Requires(Perm.PAYMENT_ALLOCATE)]

    @extend_schema(operation_id='payment_allocations_reverse', tags=['enrollments'],
                   request=ReversePaymentSerializer, responses={201: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request, allocation_id):
        data = ReversePaymentSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        enrollment = payment_service.reverse_payment(user=request.user, allocation_id=allocation_id,
                                                     reason=data.validated_data['reason'])
        return Response(enrollment_detail(get_enrollment(request.user, enrollment.id), request.user),
                        status=status.HTTP_201_CREATED)


class EnrollmentCloseView(APIView):
    permission_classes = [Requires(Perm.PARTICIPANT_WRITE)]

    @extend_schema(operation_id='enrollments_close', tags=['enrollments'], request=None,
                   responses={200: EnrollmentDetailSerializer, **DETAIL_ERRORS})
    def post(self, request, enrollment_id):
        enrollment = payment_service.close_enrollment(user=request.user, enrollment_id=enrollment_id)
        return Response(enrollment_detail(get_enrollment(request.user, enrollment.id), request.user))
