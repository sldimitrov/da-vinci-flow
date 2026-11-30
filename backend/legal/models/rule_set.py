import uuid

from django.db import models
from django.db.models import F, Q

from legal.domain.choices import RuleSetStatus


class LegalRuleSet(models.Model):
    """A versioned bundle of legal values for a date range (spec 07 §8.4, spec 11 §3; ADR-0003).

    MVP: one rule set covers every dimension for its range. Insurance picks the set by service month,
    tax by payment date. An ACTIVE row is never edited: a change is a new version (DRAFT), which the
    accountant activates; the previous ACTIVE version of the same code becomes RETIRED. Calculations
    pin the row they used, so history never changes. Not company-scoped: the law is the same for all.
    """

    Status = RuleSetStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=64)          # BG-CIVIL-2026-08
    jurisdiction = models.CharField(max_length=2, default='BG')
    version_no = models.IntegerField()
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)   # inclusive; null = open end
    status = models.CharField(max_length=32, choices=RuleSetStatus.choices, default=RuleSetStatus.DRAFT)
    parameters = models.JSONField()                  # legal.domain.parameters, canonical form
    parameters_schema_version = models.IntegerField(default=1)
    source_notes = models.TextField(null=True, blank=True)
    checksum = models.CharField(max_length=64)       # sha256 of the canonical parameters
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True,
                                   related_name='+')  # null: seeded by a migration
    updated_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    activated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True,
                                     related_name='+')
    lock_version = models.IntegerField(default=1)

    class Meta:
        db_table = 'legal_rule_sets'
        constraints = [
            models.UniqueConstraint(fields=['code', 'version_no'], name='uq_legal_rule_sets__version'),
            models.UniqueConstraint(fields=['code'], condition=Q(status=RuleSetStatus.ACTIVE),
                                    name='uq_legal_rule_sets__one_active'),
            models.CheckConstraint(condition=Q(valid_to__isnull=True) | Q(valid_to__gte=F('valid_from')),
                                   name='ck_legal_rule_sets__validity'),
            models.CheckConstraint(condition=Q(version_no__gte=1), name='ck_legal_rule_sets__version'),
            models.CheckConstraint(condition=Q(status__in=RuleSetStatus.values), name='ck_legal_rule_sets__status'),
        ]
        indexes = [
            models.Index(fields=['jurisdiction', 'valid_from', 'valid_to'], name='ix_legal_rules__validity'),
        ]

    def __str__(self):
        return f'{self.code} v{self.version_no}'
