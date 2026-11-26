import uuid

from django.db import models
from django.db.models import Q

from trainers.domain.choices import AcceptanceStatus

FINAL_ACCEPTED = [AcceptanceStatus.ACCEPTED, AcceptanceStatus.ACCEPTED_WITH_REMARKS]


class Acceptance(models.Model):
    """Acceptance of the completed work, the data of protocol 03 (spec 07 §6.7). Versioned.

    Agreed additions (UC-B6, 2026-10-30): delivered_volume and activities hold what the protocol
    lists as delivered. A finalized acceptance is locked; after a rejection a new version starts.
    """

    Status = AcceptanceStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assignment = models.ForeignKey('trainers.TrainerAssignment', on_delete=models.PROTECT,
                                   related_name='acceptances')
    version_no = models.IntegerField()
    status = models.CharField(max_length=40, choices=AcceptanceStatus.choices, default=AcceptanceStatus.DRAFT)
    delivered_volume = models.TextField(null=True, blank=True)   # e.g. "24 учебни часа, 12 занятия"
    activities = models.TextField(null=True, blank=True)         # topics, materials, evidence
    acceptance_date = models.DateField(null=True, blank=True)
    remarks = models.TextField(null=True, blank=True)
    accepted_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    locked_at = models.DateTimeField(null=True, blank=True)
    supersedes_acceptance = models.OneToOneField('self', on_delete=models.PROTECT, null=True, blank=True,
                                                 related_name='superseded_by')
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'acceptances'
        constraints = [
            models.UniqueConstraint(fields=['assignment', 'version_no'], name='uq_acceptances__version'),
            models.UniqueConstraint(fields=['assignment'], condition=Q(status__in=FINAL_ACCEPTED),
                                    name='uq_acceptances__one_accepted'),
            models.UniqueConstraint(fields=['assignment'], condition=Q(status=AcceptanceStatus.DRAFT),
                                    name='uq_acceptances__one_draft'),
            models.CheckConstraint(condition=Q(version_no__gte=1), name='ck_acceptances__version'),
            models.CheckConstraint(condition=Q(status__in=AcceptanceStatus.values), name='ck_acceptances__status'),
            models.CheckConstraint(condition=Q(status=AcceptanceStatus.DRAFT) | Q(acceptance_date__isnull=False),
                                   name='ck_acceptances__final_date'),
        ]

    def __str__(self):
        return f'{self.assignment_id}/{self.version_no}'
