from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse


class SmokeTests(TestCase):
    """Basic checks that the project boots and talks to the database."""

    def test_admin_login_page_loads(self):
        response = self.client.get(reverse('admin:login'))
        self.assertEqual(response.status_code, 200)

    def test_database_read_write(self):
        User = get_user_model()
        User.objects.create_user(username='smoke')
        self.assertTrue(User.objects.filter(username='smoke').exists())
