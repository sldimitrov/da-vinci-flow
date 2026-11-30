"""Commands that change who has which role."""
from core.models import Role, UserRole
from core.selectors.rbac import clear_permission_cache


def assign_roles(user, role_codes):
    """Give the user these roles (already assigned ones are kept)."""
    roles = list(Role.objects.filter(code__in=role_codes))
    missing = set(role_codes) - {role.code for role in roles}
    if missing:
        raise ValueError(f'Unknown role codes: {sorted(missing)}')
    for role in roles:
        UserRole.objects.get_or_create(user=user, role=role)
    clear_permission_cache(user)
