import importlib

from django.test import SimpleTestCase, override_settings
from django.urls import clear_url_caches

import davinciflow.urls


class AdminRoutingTests(SimpleTestCase):
    """/admin exists only when ADMIN_ENABLED: local development, or a server that
    switched it on with DJANGO_ADMIN_ENABLED (ADR-0001 decision 9, ADR-0005)."""

    def _routes(self):
        clear_url_caches()
        module = importlib.reload(davinciflow.urls)
        return [str(pattern.pattern) for pattern in module.urlpatterns]

    def tearDown(self):
        # Restore the URLconf for the real settings.
        self._routes()

    @override_settings(ADMIN_ENABLED=False)
    def test_admin_not_routed_when_disabled(self):
        self.assertNotIn('admin/', self._routes())

    @override_settings(ADMIN_ENABLED=True)
    def test_admin_routed_when_enabled(self):
        self.assertIn('admin/', self._routes())
