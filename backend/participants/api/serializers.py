"""Process A API shapes. Input and output are separate (spec 06 §15); money is
a decimal string on the wire (spec 06 §5.1)."""
from decimal import Decimal

from rest_framework import serializers

from participants.domain.choices import (
    EnrollmentStatus,
    ParticipantStatus,
    PayerMode,
    PayerType,
    PlanType,
)
from participants.services.enrollments import INSTALLMENTS, ONE_TIME


def money(**kwargs):
    return serializers.DecimalField(max_digits=18, decimal_places=2, **kwargs)


# ---------------------------------------------------------------- participants

class ParticipantCreateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)


class ParticipantSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField(allow_null=True)
    phone = serializers.CharField(allow_null=True)
    status = serializers.ChoiceField(choices=ParticipantStatus.choices)


# ---------------------------------------------------------------- payers

class PayerCreateSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=PayerType.choices, default=PayerType.PERSON)
    display_name = serializers.CharField(max_length=255)
    company_identifier = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)
    billing_address = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    email = serializers.EmailField(required=False, allow_blank=True, allow_null=True)
    phone = serializers.CharField(max_length=32, required=False, allow_blank=True, allow_null=True)


class PayerSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    type = serializers.ChoiceField(choices=PayerType.choices)
    display_name = serializers.CharField()
    email = serializers.EmailField(allow_null=True)
    phone = serializers.CharField(allow_null=True)


# ---------------------------------------------------------------- enrollments

class EnrollmentCreateSerializer(serializers.Serializer):
    course_id = serializers.UUIDField()
    participant_id = serializers.UUIDField()
    payer_mode = serializers.ChoiceField(choices=PayerMode.choices, default=PayerMode.SELF)
    payer_id = serializers.UUIDField(required=False, allow_null=True)
    invoice_requested = serializers.BooleanField(default=False)


class EnrollmentPriceSerializer(serializers.Serializer):
    list_price = money(min_value=0)
    # A real Decimal: DRF does not convert default values.
    discount_amount = money(min_value=0, default=Decimal('0.00'))


class InstallmentInputSerializer(serializers.Serializer):
    due_date = serializers.DateField()
    amount = money()
    description = serializers.CharField(max_length=255, required=False, allow_blank=True, allow_null=True)


class EnrollmentPaymentPlanSerializer(serializers.Serializer):
    option = serializers.ChoiceField(choices=[(ONE_TIME, 'One-time payment'), (INSTALLMENTS, 'Monthly installments')])
    # Optional: without installments the system proposes them (one per course month).
    installments = InstallmentInputSerializer(many=True, required=False)


class CourseRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    name = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    status = serializers.CharField()


class ParticipantRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    code = serializers.CharField()
    full_name = serializers.CharField()


class PayerRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    display_name = serializers.CharField()


class InstallmentSerializer(serializers.Serializer):
    sequence_no = serializers.IntegerField()
    due_date = serializers.DateField()
    amount = money()
    description = serializers.CharField(allow_null=True)
    # PAID, DUE (not late yet) or OVERDUE.
    state = serializers.ChoiceField(choices=['PAID', 'DUE', 'OVERDUE'])
    paid_on = serializers.DateField(allow_null=True)
    # The confirmed payment, for reversing it.
    allocation_id = serializers.UUIDField(allow_null=True)


class PaymentPlanSerializer(serializers.Serializer):
    plan_type = serializers.ChoiceField(choices=PlanType.choices)
    total_amount = money()
    currency = serializers.CharField()
    installments = InstallmentSerializer(many=True)


class EnrollmentSerializer(serializers.Serializer):
    """An enrollment in lists."""

    id = serializers.UUIDField()
    code = serializers.CharField()
    course = CourseRefSerializer()
    participant = ParticipantRefSerializer()
    payer_mode = serializers.ChoiceField(choices=PayerMode.choices)
    payer = PayerRefSerializer(allow_null=True)
    agreed_price = money(allow_null=True)
    currency = serializers.CharField()
    status = serializers.ChoiceField(choices=EnrollmentStatus.choices)
    paid = money()
    outstanding = money()
    overdue = money()
    payment_status = serializers.ChoiceField(choices=['UNPAID', 'PARTIAL', 'PAID'])


class EnrollmentDetailSerializer(EnrollmentSerializer):
    """One enrollment with its price, plan and what can be done next."""

    list_price = money(allow_null=True, source='list_price_snapshot')
    discount_amount = money()
    invoice_requested = serializers.BooleanField()
    payment_plan = PaymentPlanSerializer(allow_null=True)
    allowed_actions = serializers.ListField(child=serializers.ChoiceField(choices=[
        'set_price', 'set_payment_plan', 'activate', 'confirm_payment', 'reverse_payment', 'close']))
    activation_blockers = serializers.ListField(child=serializers.CharField())
    close_blockers = serializers.ListField(child=serializers.CharField())


class ConfirmPaymentsSerializer(serializers.Serializer):
    # Installment numbers paid with this payment; several = "paid for X months".
    installments = serializers.ListField(child=serializers.IntegerField(min_value=1), min_length=1)
    # The day the money arrived; defaults to today.
    received_on = serializers.DateField(required=False)


class ReversePaymentSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=1000)


class EnrollmentFilterSerializer(serializers.Serializer):
    """Query parameters of the enrollment list (spec 08 §12)."""

    course_id = serializers.UUIDField(required=False)
    participant_id = serializers.UUIDField(required=False)
    status = serializers.ChoiceField(choices=EnrollmentStatus.choices, required=False)
    q = serializers.CharField(required=False, allow_blank=True, max_length=100)
    payment_status = serializers.ChoiceField(choices=['UNPAID', 'PARTIAL', 'PAID'], required=False)
    overdue = serializers.BooleanField(required=False, allow_null=True, default=None)
