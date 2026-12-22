import uuid

from django.db import models
from django.db.models import F, Q

from courses.domain.status_flow import CourseStatus


class Course(models.Model):
    """A training course (spec 02 Course, spec 07 §5.1).

    Not an LMS: no attendance, materials or homework. Status changes only
    through courses.services.courses (see courses.domain.status_flow).
    """

    Status = CourseStatus

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='courses')
    # Immutable human code, e.g. CRS-2026-0001 (core.services.codes).
    code = models.CharField(max_length=32, editable=False)
    # The school's own course ID, e.g. 01-PYTHON. Not unique: the same course can run again next year.
    catalog_code = models.CharField(max_length=32, null=True, blank=True)
    name = models.CharField(max_length=255)
    start_date = models.DateField()
    end_date = models.DateField()
    # Default price only; each enrollment keeps its own agreed price (spec 02).
    standard_price = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=32, choices=CourseStatus.choices, default=CourseStatus.DRAFT)
    notes = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    lock_version = models.IntegerField(default=1)

    class Meta:
        db_table = 'courses'
        constraints = [
            models.UniqueConstraint(fields=['company', 'code'], name='uq_courses__company_code'),
            models.CheckConstraint(condition=Q(end_date__gte=F('start_date')), name='ck_courses__end_after_start'),
            models.CheckConstraint(
                condition=Q(standard_price__isnull=True) | Q(standard_price__gte=0),
                name='ck_courses__standard_price_non_negative',
            ),
            models.CheckConstraint(condition=Q(currency__regex=r'^[A-Z]{3}$'), name='ck_courses__currency_iso'),
            models.CheckConstraint(condition=Q(status__in=CourseStatus.values), name='ck_courses__status_valid'),
        ]
        indexes = [
            models.Index(fields=['company', 'status'], name='ix_courses__company_status'),
            models.Index(fields=['start_date', 'end_date'], name='ix_courses__dates'),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'
