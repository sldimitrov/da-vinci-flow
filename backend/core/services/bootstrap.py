"""Controlled provisioning of the first company and its first user (spec 09)."""
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from core.managers import normalize_email
from core.models import Company, User


class BootstrapError(Exception):
    pass


@transaction.atomic
def bootstrap_admin(*, legal_name, eik, registered_address, default_currency, email, full_name, password):
    """Create the first company and user. Only allowed while no user exists."""
    if User.objects.exists():
        raise BootstrapError('Users already exist; bootstrap only runs on an empty database.')

    company = Company(
        legal_name=legal_name,
        eik=eik,
        registered_address=registered_address,
        default_currency=default_currency.upper(),
    )
    company.full_clean()
    company.save()

    user = User(company=company, email=normalize_email(email), full_name=full_name)
    # Raises ValidationError for weak passwords (AUTH_PASSWORD_VALIDATORS).
    validate_password(password, user)
    user.set_password(password)
    user.full_clean()
    user.save()
    return company, user
