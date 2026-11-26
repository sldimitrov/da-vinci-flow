"""Legal rule set APIs (spec 11 §19; ADR-0003). One class per operation.

Read: REPORT_VIEW (admin and accountant). New version / edit a draft: SETTINGS_WRITE (admin).
Activate: CALCULATION_APPROVE (the accountant).
"""
from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.exceptions import NotFound
from rest_framework.response import Response
from rest_framework.views import APIView

from core.rbac import Perm
from core.selectors.rbac import get_permission_codes
from legal.domain.choices import RuleSetStatus
from legal.domain.parameters import Cohort, ROUNDING_POLICIES
from legal.selectors.rule_sets import rule_set_get, rule_set_latest_version, rule_set_list
from legal.services.rule_sets import rule_set_activate, rule_set_create_version, rule_set_update
from shared.api.permissions import Requires
from shared.api.serializers import ErrorResponseSerializer

TAGS = ['legal-rule-sets']
ERRORS = {401: ErrorResponseSerializer, 403: ErrorResponseSerializer}
COMMAND_ERRORS = {**ERRORS, 404: ErrorResponseSerializer, 409: ErrorResponseSerializer,
                  422: ErrorResponseSerializer}
ACTIONS = ['new_version', 'update', 'activate']


class ComponentSerializer(serializers.Serializer):
    class Meta:
        ref_name = 'LegalRuleComponent'

    code = serializers.CharField(max_length=32)
    label = serializers.CharField(max_length=100)
    cohort = serializers.ChoiceField(choices=list(Cohort.VALUES))
    # Fractions as decimal strings: '0.0658' = 6,58%.
    person_rate = serializers.CharField(max_length=16)
    payer_rate = serializers.CharField(max_length=16)


class ParametersSerializer(serializers.Serializer):
    """The values, as decimal strings (rates as fractions: '0.25' = 25%). Validated by the service."""

    class Meta:
        ref_name = 'LegalRuleParameters'

    recognized_expense_rate = serializers.CharField(max_length=16)
    advance_tax_rate = serializers.CharField(max_length=16)
    min_monthly_wage = serializers.CharField(max_length=16)
    max_monthly_insurable_income = serializers.CharField(max_length=16)
    rounding = serializers.ChoiceField(choices=list(ROUNDING_POLICIES))
    components = ComponentSerializer(many=True)


class RuleSetListApi(APIView):
    permission_classes = [Requires(Perm.REPORT_VIEW)]

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'LegalRuleSetListItem'

        id = serializers.UUIDField()
        code = serializers.CharField()
        version_no = serializers.IntegerField()
        valid_from = serializers.DateField()
        valid_to = serializers.DateField(allow_null=True)
        status = serializers.ChoiceField(choices=RuleSetStatus.choices)
        activated_at = serializers.DateTimeField(allow_null=True)

    @extend_schema(operation_id='legal_rule_sets_list', tags=TAGS,
                   responses={200: OutputSerializer(many=True), **ERRORS})
    def get(self, request):
        return Response(self.OutputSerializer(rule_set_list(), many=True).data)


class RuleSetDetailApi(APIView):
    permission_classes = [Requires(Perm.REPORT_VIEW)]

    class OutputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'LegalRuleSetDetail'

        id = serializers.UUIDField()
        code = serializers.CharField()
        jurisdiction = serializers.CharField()
        version_no = serializers.IntegerField()
        valid_from = serializers.DateField()
        valid_to = serializers.DateField(allow_null=True)
        status = serializers.ChoiceField(choices=RuleSetStatus.choices)
        parameters = ParametersSerializer()
        source_notes = serializers.CharField(allow_null=True)
        checksum = serializers.CharField()
        created_at = serializers.DateTimeField()
        activated_at = serializers.DateTimeField(allow_null=True)
        lock_version = serializers.IntegerField()
        allowed_actions = serializers.ListField(child=serializers.ChoiceField(choices=ACTIONS))

    @extend_schema(operation_id='legal_rule_sets_retrieve', tags=TAGS,
                   responses={200: OutputSerializer, 404: ErrorResponseSerializer, **ERRORS})
    def get(self, request, rule_set_id):
        rule_set = rule_set_get(rule_set_id=rule_set_id)
        if rule_set is None:
            raise NotFound()
        return Response(rule_set_detail_data(rule_set, user=request.user))


class RuleSetUpdateApi(APIView):
    permission_classes = [Requires(Perm.SETTINGS_WRITE)]

    class InputSerializer(serializers.Serializer):
        class Meta:
            ref_name = 'LegalRuleSetUpdate'

        valid_from = serializers.DateField(required=False)
        valid_to = serializers.DateField(required=False, allow_null=True)
        parameters = ParametersSerializer(required=False)
        source_notes = serializers.CharField(required=False, allow_blank=True, allow_null=True)

    @extend_schema(operation_id='legal_rule_sets_partial_update', tags=TAGS, request=InputSerializer,
                   responses={200: RuleSetDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def patch(self, request, rule_set_id):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        if 'parameters' in data:
            data['parameters'] = _plain(data['parameters'])
        rule_set = rule_set_update(user=request.user, rule_set_id=rule_set_id, data=data)
        return Response(rule_set_detail_data(rule_set, user=request.user))


class RuleSetNewVersionApi(APIView):
    permission_classes = [Requires(Perm.SETTINGS_WRITE)]

    @extend_schema(operation_id='legal_rule_sets_new_version', tags=TAGS, request=None,
                   responses={201: RuleSetDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, rule_set_id):
        draft = rule_set_create_version(user=request.user, rule_set_id=rule_set_id)
        return Response(rule_set_detail_data(draft, user=request.user), status=status.HTTP_201_CREATED)


class RuleSetActivateApi(APIView):
    permission_classes = [Requires(Perm.CALCULATION_APPROVE)]

    @extend_schema(operation_id='legal_rule_sets_activate', tags=TAGS, request=None,
                   responses={200: RuleSetDetailApi.OutputSerializer, **COMMAND_ERRORS})
    def post(self, request, rule_set_id):
        rule_set = rule_set_activate(user=request.user, rule_set_id=rule_set_id)
        return Response(rule_set_detail_data(rule_set, user=request.user))


def rule_set_detail_data(rule_set, *, user) -> dict:
    codes = get_permission_codes(user)
    actions = []
    latest = rule_set_latest_version(code=rule_set.code)
    has_draft = latest is not None and latest.status == RuleSetStatus.DRAFT
    if Perm.SETTINGS_WRITE in codes and not has_draft:
        actions.append('new_version')
    if rule_set.status == RuleSetStatus.DRAFT:
        if Perm.SETTINGS_WRITE in codes:
            actions.append('update')
        if Perm.CALCULATION_APPROVE in codes:
            actions.append('activate')
    return RuleSetDetailApi.OutputSerializer({
        **{f: getattr(rule_set, f) for f in ('id', 'code', 'jurisdiction', 'version_no', 'valid_from', 'valid_to',
                                             'status', 'parameters', 'source_notes', 'checksum', 'created_at',
                                             'activated_at', 'lock_version')},
        'allowed_actions': actions,
    }).data


def _plain(value):
    """Validated serializer data (OrderedDicts) as plain dicts and lists for the service."""
    if isinstance(value, dict):
        return {k: _plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value
