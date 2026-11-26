"""Legal rule set commands (spec 11 §16; ADR-0003).

new version (SETTINGS_WRITE): a DRAFT copy of the latest version of a code.
update (SETTINGS_WRITE): values and dates of a DRAFT only.
activate (CALCULATION_APPROVE, the accountant): DRAFT → ACTIVE; the previous ACTIVE version of the
same code → RETIRED. An ACTIVE row is never changed, so pinned calculations keep their values.
"""
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from audit.services.record import record_audit
from core.models import User
from legal.domain.choices import RuleSetStatus
from legal.domain.parameters import ParameterError, parameters_checksum, parameters_dump, parameters_parse
from legal.models import LegalRuleSet
from legal.selectors.rule_sets import rule_set_overlapping_active
from shared.domain.errors import DomainError


@transaction.atomic
def rule_set_create_version(*, user: User, rule_set_id: UUID) -> LegalRuleSet:
    """A DRAFT copy of the latest version of this code; only one DRAFT per code at a time."""
    source = _lock(rule_set_id=rule_set_id)
    latest = LegalRuleSet.objects.select_for_update().filter(code=source.code).order_by('-version_no').first()
    if LegalRuleSet.objects.filter(code=source.code, status=RuleSetStatus.DRAFT).exists():
        raise DomainError('RULE_SET_DRAFT_EXISTS', 'There is already a draft version of this rule set.',
                          details={'code': source.code})
    draft = LegalRuleSet.objects.create(
        code=latest.code, jurisdiction=latest.jurisdiction, version_no=latest.version_no + 1,
        valid_from=latest.valid_from, valid_to=latest.valid_to, parameters=latest.parameters,
        parameters_schema_version=latest.parameters_schema_version, source_notes=latest.source_notes,
        checksum=latest.checksum, created_by=user,
    )
    record_audit(actor=user, action='LEGAL_RULE_VERSION_CREATED', resource=draft, company=user.company,
                 after={'code': draft.code, 'version_no': draft.version_no},
                 metadata={'copied_from_version': latest.version_no})
    return draft


@transaction.atomic
def rule_set_update(*, user: User, rule_set_id: UUID, data: dict) -> LegalRuleSet:
    """Change a DRAFT: dates, parameters (validated) and source notes."""
    rule_set = _lock(rule_set_id=rule_set_id)
    if rule_set.status != RuleSetStatus.DRAFT:
        raise DomainError('RULE_SET_LOCKED', 'An active or retired rule set cannot be changed; create a new version.',
                          details={'status': rule_set.status})
    changed = []
    if 'parameters' in data:
        try:
            parsed = parameters_parse(data['parameters'])
        except ParameterError as error:
            raise DomainError('RULE_PARAMETERS_INVALID', 'Some values are invalid.',
                              details={'fields': error.errors}, http_status=422) from error
        # Compared by value: "0.1" and "0.10" are the same rate and don't count as a change.
        if parsed != parameters_parse(rule_set.parameters):
            rule_set.parameters = parameters_dump(parsed)
            rule_set.checksum = parameters_checksum(parsed)
            changed.append('parameters')
    for field in ('valid_from', 'valid_to', 'source_notes'):
        if field in data and getattr(rule_set, field) != data[field]:
            setattr(rule_set, field, data[field])
            changed.append(field)
    if rule_set.valid_to is not None and rule_set.valid_to < rule_set.valid_from:
        raise DomainError('RULE_SET_DATES_INVALID', 'The end date is before the start date.',
                          details={'field': 'valid_to'}, http_status=422)
    if changed:
        rule_set.updated_at = timezone.now()
        rule_set.lock_version += 1
        rule_set.save(update_fields=[*changed, 'checksum', 'updated_at', 'lock_version'])
        record_audit(actor=user, action='LEGAL_RULE_UPDATED', resource=rule_set, company=user.company,
                     metadata={'changed_fields': changed, 'version_no': rule_set.version_no,
                               'checksum': rule_set.checksum})
    return rule_set


@transaction.atomic
def rule_set_activate(*, user: User, rule_set_id: UUID) -> LegalRuleSet:
    """DRAFT → ACTIVE (spec 11 §16.1 checks: valid values, no overlap with another active set)."""
    rule_set = _lock(rule_set_id=rule_set_id)
    if rule_set.status != RuleSetStatus.DRAFT:
        raise DomainError('INVALID_STATE', 'Only a draft rule set can be activated.',
                          details={'status': rule_set.status})
    try:
        parameters_parse(rule_set.parameters)
    except ParameterError as error:
        raise DomainError('RULE_PARAMETERS_INVALID', 'Some values are invalid.',
                          details={'fields': error.errors}, http_status=422) from error
    overlapping = rule_set_overlapping_active(rule_set=rule_set)
    if overlapping:
        raise DomainError('LEGAL_RULE_OVERLAP', 'Another active rule set covers part of this period.',
                          details={'codes': sorted(r.code for r in overlapping)})

    previous = (LegalRuleSet.objects.select_for_update()
                .filter(code=rule_set.code, status=RuleSetStatus.ACTIVE).first())
    if previous is not None:
        previous.status = RuleSetStatus.RETIRED
        previous.save(update_fields=['status'])
    rule_set.status = RuleSetStatus.ACTIVE
    rule_set.activated_at = timezone.now()
    rule_set.activated_by = user
    rule_set.lock_version += 1
    rule_set.save(update_fields=['status', 'activated_at', 'activated_by', 'lock_version'])
    record_audit(actor=user, action='LEGAL_RULE_ACTIVATED', resource=rule_set, company=user.company,
                 before={'status': RuleSetStatus.DRAFT}, after={'status': RuleSetStatus.ACTIVE},
                 metadata={'code': rule_set.code, 'version_no': rule_set.version_no, 'checksum': rule_set.checksum,
                           'retired_version': previous.version_no if previous else None})
    return rule_set


def _lock(*, rule_set_id: UUID) -> LegalRuleSet:
    rule_set = LegalRuleSet.objects.select_for_update().filter(pk=rule_set_id).first()
    if rule_set is None:
        raise DomainError('NOT_FOUND', 'Not found.', http_status=404)
    return rule_set
