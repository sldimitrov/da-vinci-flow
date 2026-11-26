from django.apps import AppConfig


class LegalConfig(AppConfig):
    """Versioned legal values (rates, thresholds) for the fee calculation (spec 11; ADR-0003)."""

    name = 'legal'
