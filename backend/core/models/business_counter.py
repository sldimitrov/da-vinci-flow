from django.db import models
from django.db.models import Q


class BusinessCounter(models.Model):
    """Next number per company and counter, e.g. COURSE:2026 → 13 (spec 07 §4.6).

    Use core.services.codes.next_code(); never read-modify-write this table directly.
    """

    pk = models.CompositePrimaryKey('company_id', 'counter_key')
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='+')
    counter_key = models.CharField(max_length=96)
    next_value = models.BigIntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'business_counters'
        constraints = [
            models.CheckConstraint(condition=Q(next_value__gt=0), name='ck_business_counters__next_value_positive'),
        ]

    def __str__(self):
        return f'{self.counter_key} → {self.next_value}'
