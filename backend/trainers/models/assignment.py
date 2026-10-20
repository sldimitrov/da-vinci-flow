import uuid

from django.db import models
from django.db.models import F, Q

from trainers.domain.choices import AssignmentStatus


class TrainerAssignment(models.Model):
    """A trainer assigned to one course: the Process B workflow root (spec 07 §6.2).

    The fee is not stored here: it belongs to the signed contract (spec 03 §5.2).
    """

    Status = AssignmentStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='trainer_assignments')
    code = models.CharField(max_length=32, editable=False)  # TAS-2026-0001
    trainer = models.ForeignKey('trainers.Trainer', on_delete=models.PROTECT, related_name='assignments')
    course = models.ForeignKey('courses.Course', on_delete=models.PROTECT, related_name='trainer_assignments')
    assignment_label = models.CharField(max_length=255, null=True, blank=True)
    service_start_date = models.DateField()
    service_end_date = models.DateField()
    status = models.CharField(max_length=32, choices=AssignmentStatus.choices, default=AssignmentStatus.DRAFT)
    completed_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    lock_version = models.IntegerField(default=1)

    class Meta:
        db_table = 'trainer_assignments'
        constraints = [
            models.UniqueConstraint(fields=['company', 'code'], name='uq_trainer_assignments__company_code'),
            # One live assignment per trainer and course (409 DUPLICATE_ACTIVE_ASSIGNMENT, spec 03 B-CMD-03).
            models.UniqueConstraint(fields=['trainer', 'course'], condition=~Q(status=AssignmentStatus.CANCELLED),
                                    name='uq_trainer_assignments__live_pair'),
            models.CheckConstraint(condition=Q(service_end_date__gte=F('service_start_date')),
                                   name='ck_trainer_assignments__period'),
            models.CheckConstraint(condition=Q(status__in=AssignmentStatus.values),
                                   name='ck_trainer_assignments__status'),
        ]
        indexes = [
            # Shortened names: Django allows at most 30 characters.
            models.Index(fields=['trainer', 'status'], name='ix_tr_assign__trainer_status'),
            models.Index(fields=['course', 'status'], name='ix_tr_assign__course_status'),
        ]

    def __str__(self):
        return self.code
