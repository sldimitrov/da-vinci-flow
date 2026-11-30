from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """Home dashboard (spec 12 §7.1): read-only action queues across the processes. No models."""

    name = 'dashboard'
