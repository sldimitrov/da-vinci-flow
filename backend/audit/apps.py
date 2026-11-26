from django.apps import AppConfig


class AuditConfig(AppConfig):
    """Append-only audit trail of business-significant actions."""

    name = 'audit'
