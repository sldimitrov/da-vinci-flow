import uuid

from django.db import models
from django.db.models import Q

from participants.domain.choices import EnrollmentStatus, PayerMode


class Enrollment(models.Model):
    """One participant in one course; the root of Process A (spec 07 §7.3).

    The price is typed in per enrollment and copied here, so later course
    changes never affect it (spec 04 A-INV-04). agreed_price is what's owed.
    """

    Status = EnrollmentStatus
    PayerMode = PayerMode

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Not in spec 07 §7.3: codes are numbered per company, so the code is
    # unique per company (same reasoning as spec 07 §23 for other roots).
    company = models.ForeignKey('core.Company', on_delete=models.PROTECT, related_name='enrollments')
    code = models.CharField(max_length=32, editable=False)  # ENR-2026-0001
    course = models.ForeignKey('courses.Course', on_delete=models.PROTECT, related_name='enrollments')
    participant = models.ForeignKey('participants.Participant', on_delete=models.PROTECT, related_name='enrollments')
    payer_mode = models.CharField(max_length=16, choices=PayerMode.choices, default=PayerMode.SELF)
    payer = models.ForeignKey('participants.Payer', on_delete=models.PROTECT, null=True, blank=True,
                              related_name='enrollments')
    # Set by the price command; NULL until then (the spec's NOT NULL applies from activation on).
    list_price_snapshot = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    discount_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    agreed_price = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3)
    invoice_requested = models.BooleanField(default=False)
    registered_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=32, choices=EnrollmentStatus.choices, default=EnrollmentStatus.DRAFT)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey('core.User', on_delete=models.PROTECT, related_name='+')
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey('core.User', on_delete=models.PROTECT, null=True, blank=True, related_name='+')
    lock_version = models.IntegerField(default=1)

    class Meta:
        db_table = 'enrollments'
        constraints = [
            models.UniqueConstraint(fields=['company', 'code'], name='uq_enrollments__company_code'),
            # The same participant can't be enrolled twice in a course (a cancelled enrollment doesn't count).
            models.UniqueConstraint(
                fields=['course', 'participant'],
                condition=~Q(status=EnrollmentStatus.CANCELLED),
                name='uq_enrollments__course_participant_not_cancelled',
            ),
            models.CheckConstraint(
                condition=Q(discount_amount__gte=0)
                & (Q(list_price_snapshot__isnull=True) | Q(list_price_snapshot__gte=0))
                & (Q(agreed_price__isnull=True) | Q(agreed_price__gte=0)),
                name='ck_enrollments__amounts_non_negative',
            ),
            models.CheckConstraint(
                condition=Q(payer_mode=PayerMode.EXTERNAL, payer__isnull=False)
                | Q(payer_mode=PayerMode.SELF, payer__isnull=True),
                name='ck_enrollments__payer_matches_mode',
            ),
            # Once active, the price must be set (spec 07 §7.3: NOT NULL).
            models.CheckConstraint(
                condition=Q(status=EnrollmentStatus.DRAFT) | Q(agreed_price__isnull=False, list_price_snapshot__isnull=False),
                name='ck_enrollments__price_set_after_draft',
            ),
            models.CheckConstraint(condition=Q(status__in=EnrollmentStatus.values), name='ck_enrollments__status_valid'),
            models.CheckConstraint(condition=Q(payer_mode__in=PayerMode.values), name='ck_enrollments__payer_mode_valid'),
            models.CheckConstraint(condition=Q(currency__regex=r'^[A-Z]{3}$'), name='ck_enrollments__currency_iso'),
        ]
        indexes = [
            models.Index(fields=['course', 'status'], name='ix_enrollments__course_status'),
            models.Index(fields=['participant'], name='ix_enrollments__participant'),
        ]

    def __str__(self):
        return self.code
