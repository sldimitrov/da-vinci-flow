from django.db import models


class RuleSetStatus(models.TextChoices):
    """Spec 07 §8.4 (MVP: no REVIEW/REVOKED yet). Only ACTIVE is used by calculations."""

    DRAFT = 'DRAFT', 'Draft'
    ACTIVE = 'ACTIVE', 'Active'
    RETIRED = 'RETIRED', 'Retired'
