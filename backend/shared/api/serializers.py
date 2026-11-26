"""Response shapes shared by every API (spec 06 §6). Used for the OpenAPI
description, so the frontend's generated types match what the API returns."""
from rest_framework import serializers


class FieldErrorSerializer(serializers.Serializer):
    field = serializers.CharField()
    code = serializers.CharField()
    message = serializers.CharField()


class ErrorObjectSerializer(serializers.Serializer):
    code = serializers.CharField(help_text='Stable machine code; clients branch on this, never on the message.')
    message = serializers.CharField()
    details = serializers.DictField(required=False)
    field_errors = FieldErrorSerializer(many=True)
    request_id = serializers.CharField(allow_null=True)


class ErrorResponseSerializer(serializers.Serializer):
    """The spec 06 §6.2 error envelope: {"error": {...}}."""

    error = ErrorObjectSerializer()


class LiveResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['ok'])


class ReadyChecksSerializer(serializers.Serializer):
    database = serializers.CharField()
    migrations = serializers.CharField()


class ReadyResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=['ok'])
    checks = ReadyChecksSerializer()
