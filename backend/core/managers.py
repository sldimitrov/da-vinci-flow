from django.contrib.auth.base_user import BaseUserManager


def normalize_email(email):
    """Emails are stored lowercase, so uniqueness and login ignore case (ADR-0001 decision 8)."""
    return (email or '').strip().lower()


class UserManager(BaseUserManager):
    def get_by_natural_key(self, email):
        # Login looks the user up by email: match regardless of how it's typed.
        return self.get(email=normalize_email(email))

    def create_user(self, email, full_name, company, password=None, **extra_fields):
        if not email:
            raise ValueError('Users must have an email address.')
        user = self.model(email=normalize_email(email), full_name=full_name, company=company, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, *args, **kwargs):
        # Django's createsuperuser can't provide a company. The first admin is
        # created by controlled provisioning instead (spec 09).
        raise NotImplementedError('Use `python manage.py bootstrap_admin` to create the first user.')
