"""Commands that create users."""
from django.contrib.auth.password_validation import validate_password
from django.db import transaction

from audit.services.record import record_audit
from core.managers import normalize_email
from core.models import Company, User
from core.services.rbac import assign_roles


@transaction.atomic
def user_create(*, actor: User | None, company: Company, email: str, full_name: str, password: str,
                role_codes: list[str]) -> User:
    """A new ACTIVE user with these roles. Raises ValidationError for a weak password or a used email."""
    user = User(company=company, email=normalize_email(email), full_name=full_name.strip())
    validate_password(password, user)
    user.set_password(password)
    user.full_clean()
    user.save()
    assign_roles(user, role_codes)
    # Neither the email nor the name: they are personal data.
    record_audit(actor=actor, action='USER_CREATED', resource=user, after={'roles': sorted(role_codes)})
    return user
