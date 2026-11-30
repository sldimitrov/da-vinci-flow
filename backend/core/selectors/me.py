"""The signed-in user's own profile, for GET /auth/me (spec 06 §3.2, AUTH-03)."""
from core.selectors.rbac import get_permission_codes, get_role_codes


def get_me(user):
    return {
        'id': user.id,
        'email': user.email,
        'full_name': user.full_name,
        'company': {'id': user.company.id, 'legal_name': user.company.legal_name},
        'roles': get_role_codes(user),
        'permissions': sorted(get_permission_codes(user)),
    }
