"""Status values for Process B (spec 03, spec 07 §6)."""
from django.db import models


class TrainerStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'      # can't get new assignments (spec 03 §5.1)
    ARCHIVED = 'ARCHIVED', 'Archived'


class AssignmentStatus(models.TextChoices):
    """Spec 03 §3.1 values, in the ADR-0002 order: DRAFT → ACTIVE → COMPLETED → ACCEPTED → CALCULATED →
    CONTRACT_READY → CONTRACTED. Payout and reporting statuses are not reachable yet."""

    DRAFT = 'DRAFT', 'Draft'
    CONTRACT_READY = 'CONTRACT_READY', 'Contract ready'
    CONTRACTED = 'CONTRACTED', 'Contracted'
    ACTIVE = 'ACTIVE', 'Active'
    COMPLETED = 'COMPLETED', 'Completed'
    ACCEPTED = 'ACCEPTED', 'Accepted'
    CALCULATED = 'CALCULATED', 'Calculated'
    READY_FOR_PAYMENT = 'READY_FOR_PAYMENT', 'Ready for payment'
    PAID = 'PAID', 'Paid'
    REPORTED = 'REPORTED', 'Reported'
    CANCELLED = 'CANCELLED', 'Cancelled'


class ContractStatus(models.TextChoices):
    """Spec 07 §6.3."""

    DRAFT = 'DRAFT', 'Draft'
    SIGNED = 'SIGNED', 'Signed'
    SUPERSEDED = 'SUPERSEDED', 'Superseded'
    TERMINATED = 'TERMINATED', 'Terminated'
    CANCELLED = 'CANCELLED', 'Cancelled'


class PaymentEvent(models.TextChoices):
    AFTER_ACCEPTANCE = 'AFTER_ACCEPTANCE', 'After acceptance'   # the only one in the MVP (spec 07 §6.3)


class AcceptanceStatus(models.TextChoices):
    """Spec 07 §6.7: a finalized acceptance carries its result as the status and is locked."""

    DRAFT = 'DRAFT', 'Draft'
    ACCEPTED = 'ACCEPTED', 'Accepted'
    ACCEPTED_WITH_REMARKS = 'ACCEPTED_WITH_REMARKS', 'Accepted with remarks'
    REJECTED = 'REJECTED', 'Rejected'
    SUPERSEDED = 'SUPERSEDED', 'Superseded'


class CalculationStatus(models.TextChoices):
    """Spec 07 §6.8: an approved calculation is locked; a recalculated draft voids the old draft."""

    DRAFT = 'DRAFT', 'Draft'
    APPROVED = 'APPROVED', 'Approved'
    SUPERSEDED = 'SUPERSEDED', 'Superseded'
    VOID = 'VOID', 'Void'


class DeclarationStatus(models.TextChoices):
    """Spec 07 §6.4: a confirmed declaration is locked; a change is a new version."""

    DRAFT = 'DRAFT', 'Draft'
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    SUPERSEDED = 'SUPERSEDED', 'Superseded'
