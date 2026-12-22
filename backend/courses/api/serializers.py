"""Course API shapes. Input and output are separate (spec 06 §15); fields are
always listed explicitly, never `__all__`."""
from rest_framework import serializers

from courses.domain.status_flow import TRANSITIONS, CourseStatus


class CourseCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    # Money is a decimal string on the wire, never a float (spec 06 §5.1).
    standard_price = serializers.DecimalField(
        max_digits=18, decimal_places=2, min_value=0, required=False, allow_null=True, coerce_to_string=True,
    )
    currency = serializers.RegexField(r'^[A-Za-z]{3}$', max_length=3)
    notes = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    def validate(self, data):
        if data['end_date'] < data['start_date']:
            raise serializers.ValidationError({'end_date': 'The end date must be on or after the start date.'})
        return data


class CourseSerializer(serializers.Serializer):
    """A course in lists."""

    id = serializers.UUIDField()
    code = serializers.CharField()
    catalog_code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    start_date = serializers.DateField()
    end_date = serializers.DateField()
    standard_price = serializers.DecimalField(max_digits=18, decimal_places=2, allow_null=True)
    currency = serializers.CharField()
    status = serializers.ChoiceField(choices=CourseStatus.choices)


class CourseDetailSerializer(CourseSerializer):
    """A single course, with the actions the current user may take (spec 12 §2.1)."""

    notes = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField(allow_null=True)
    allowed_actions = serializers.ListField(child=serializers.ChoiceField(choices=list(TRANSITIONS)))


class CourseActionSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=1000)
