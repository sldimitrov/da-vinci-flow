from django.apps import AppConfig


class SharedConfig(AppConfig):
    """Cross-cutting runtime pieces used by every domain app (see ADR-0001 §4)."""

    name = 'shared'
