"""Legal rule set reads (spec 11 §19 resolve; ADR-0003)."""
import datetime
from uuid import UUID

from django.db.models import Q, QuerySet

from legal.domain.choices import RuleSetStatus
from legal.domain.parameters import RuleSetRef, parameters_parse
from legal.models import LegalRuleSet
from shared.domain.errors import DomainError


def rule_set_list() -> QuerySet[LegalRuleSet]:
    """Newest periods first, then the newest version of each code."""
    return LegalRuleSet.objects.order_by('-valid_from', 'code', '-version_no')


def rule_set_get(*, rule_set_id: UUID) -> LegalRuleSet | None:
    return LegalRuleSet.objects.filter(pk=rule_set_id).first()


def rule_set_latest_version(*, code: str) -> LegalRuleSet | None:
    return LegalRuleSet.objects.filter(code=code).order_by('-version_no').first()


def _active_on(day: datetime.date) -> QuerySet[LegalRuleSet]:
    return LegalRuleSet.objects.filter(
        status=RuleSetStatus.ACTIVE, valid_from__lte=day).filter(Q(valid_to__isnull=True) | Q(valid_to__gte=day))


def rule_set_ref_for(*, day: datetime.date) -> RuleSetRef | None:
    """The ACTIVE rule set covering `day`, pinned with its checksum; None when there is none.

    Two ACTIVE sets for the same day is a data error (activation prevents it): LEGAL_RULE_OVERLAP.
    """
    found = list(_active_on(day)[:2])
    if len(found) > 1:
        raise DomainError('LEGAL_RULE_OVERLAP', 'More than one active rule set covers this date.',
                          details={'date': day.isoformat(), 'codes': sorted(r.code for r in found)})
    if not found:
        return None
    return rule_set_ref(rule_set=found[0])


def rule_set_ref(*, rule_set: LegalRuleSet) -> RuleSetRef:
    return RuleSetRef(id=str(rule_set.id), code=rule_set.code, version_no=rule_set.version_no,
                      checksum=rule_set.checksum, parameters=parameters_parse(rule_set.parameters))


def rule_set_overlapping_active(*, rule_set: LegalRuleSet) -> list[LegalRuleSet]:
    """ACTIVE sets of other codes whose range overlaps this one's (the same code is replaced, not overlapped)."""
    overlapping = LegalRuleSet.objects.filter(status=RuleSetStatus.ACTIVE).exclude(code=rule_set.code)
    if rule_set.valid_to is not None:
        overlapping = overlapping.filter(valid_from__lte=rule_set.valid_to)
    return list(overlapping.filter(Q(valid_to__isnull=True) | Q(valid_to__gte=rule_set.valid_from)))
