from django.apps import AppConfig


class DemoDataConfig(AppConfig):
    """Synthetic demo data for development and demos (`manage.py seed_demo`). No models."""

    name = 'demo_data'
