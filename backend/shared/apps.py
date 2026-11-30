from django.apps import AppConfig


class SharedConfig(AppConfig):
    """Cross-cutting runtime pieces used by every domain app (see ADR-0001 §4)."""

    name = 'shared'

    def ready(self):
        from shared import checks  # noqa: F401 (registers the system checks)
