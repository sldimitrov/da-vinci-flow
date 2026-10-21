"""Status values for Process B (spec 03, spec 07 §6)."""
from django.db import models


class TrainerStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'      # can't get new assignments (spec 03 §5.1)
    ARCHIVED = 'ARCHIVED', 'Archived'


class AssignmentStatus(models.TextChoices):
    """Spec 03 §3.1. Only DRAFT … COMPLETED and CANCELLED are reachable for now."""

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


class DeclarationStatus(models.TextChoices):
    """Spec 07 §6.4: a confirmed declaration is locked; a change is a new version."""

    DRAFT = 'DRAFT', 'Draft'
    CONFIRMED = 'CONFIRMED', 'Confirmed'
    SUPERSEDED = 'SUPERSEDED', 'Superseded'
