import uuid

from django.db import models
from django.db.models import Q
from django.utils import timezone


class ActorType(models.TextChoices):
    USER = 'USER', 'User'
    SYSTEM_JOB = 'SYSTEM_JOB', 'System job'


class AppendOnlyError(Exception):
    pass


class AuditEvent(models.Model):
    """Who did what to which record, and when.

    Append-only: rows are only ever inserted. Besides the checks below, a
    database trigger (migration 0001) refuses UPDATE and DELETE, whoever runs them.
    Create rows only through audit.services.record.record_audit().
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='+')
    occurred_at = models.DateTimeField(default=timezone.now)
    actor_type = models.CharField(max_length=24, choices=ActorType.choices)
    # The user's or the job's ID; not a foreign key, because it can be either.
    actor_id = models.UUIDField(null=True, blank=True)
    # Stable action code, e.g. COURSE_CREATED, USER_LOGGED_IN.
    action = models.CharField(max_length=96)
    resource_type = models.CharField(max_length=64)
    resource_id = models.UUIDField()
    request_id = models.CharField(max_length=64, null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    # Allowlisted, non-secret fields only (see audit.services.record).
    before_json = models.JSONField(null=True, blank=True)
    after_json = models.JSONField(null=True, blank=True)
    # Reason, source, related IDs; never secrets.
    metadata_json = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = 'audit_events'
        ordering = ['-occurred_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(actor_type__in=ActorType.values),
                name='ck_audit_events__actor_type_valid',
            ),
            models.CheckConstraint(
                condition=Q(action__regex=r'^[A-Z][A-Z0-9_]*$'),
                name='ck_audit_events__action_code_format',
            ),
        ]
        indexes = [
            models.Index(fields=['resource_type', 'resource_id', 'occurred_at'], name='ix_audit_events__resource'),
            models.Index(fields=['company', 'occurred_at'], name='ix_audit_events__company_time'),
            models.Index(
                fields=['request_id'],
                name='ix_audit_events__request',
                condition=Q(request_id__isnull=False),
            ),
        ]

    def __str__(self):
        return f'{self.action} {self.resource_type} {self.resource_id}'

    def save(self, *args, **kwargs):
        # Friendlier error than the database trigger's, for code paths in Python.
        if not self._state.adding:
            raise AppendOnlyError('Audit events are append-only and cannot be changed.')
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError('Audit events are append-only and cannot be deleted.')
