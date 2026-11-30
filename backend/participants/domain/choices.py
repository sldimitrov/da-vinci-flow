"""Status and type values for Process A (spec 04, spec 07 §7)."""
from django.db import models


class ParticipantStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    ARCHIVED = 'ARCHIVED', 'Archived'


class PayerType(models.TextChoices):
    PERSON = 'PERSON', 'Person'              # e.g. a parent
    ORGANIZATION = 'ORGANIZATION', 'Organization'


class PayerStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    ARCHIVED = 'ARCHIVED', 'Archived'


class PayerMode(models.TextChoices):
    SELF = 'SELF', 'The participant pays'
    EXTERNAL = 'EXTERNAL', 'Someone else pays'


class EnrollmentStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'           # price and plan can still be changed
    ACTIVE = 'ACTIVE', 'Active'        # plan fixed
    CANCELLED = 'CANCELLED', 'Cancelled'
    CLOSED = 'CLOSED', 'Closed'


class PlanType(models.TextChoices):
    ONE_TIME = 'ONE_TIME', 'One-time payment'
    FIXED_INSTALLMENTS = 'FIXED_INSTALLMENTS', 'Equal installments'
    CUSTOM = 'CUSTOM', 'Custom installments'


class PlanStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    COMPLETED = 'COMPLETED', 'Completed'
    CANCELLED = 'CANCELLED', 'Cancelled'


class AllocationKind(models.TextChoices):
    INSTALLMENT = 'INSTALLMENT', 'Installment payment'
    REVERSAL = 'REVERSAL', 'Reversal of a payment'


class AllocationSource(models.TextChoices):
    MANUAL = 'MANUAL', 'Confirmed by a person'
