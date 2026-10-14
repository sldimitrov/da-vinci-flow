"""Status values for Process B (spec 03, spec 07 §6)."""
from django.db import models


class TrainerStatus(models.TextChoices):
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'      # can't get new assignments (spec 03 §5.1)
    ARCHIVED = 'ARCHIVED', 'Archived'
