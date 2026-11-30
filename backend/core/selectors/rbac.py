"""Read queries for roles and permissions."""
from core.models import Permission

# Cached on the user object, so one request runs the query at most once.
_CACHE_ATTR = '_permission_codes_cache'


def get_permission_codes(user):
    """All permission codes the user has through their roles, as a frozenset."""
    if not getattr(user, 'is_authenticated', False) or not user.is_active:
        return frozenset()
    cached = getattr(user, _CACHE_ATTR, None)
    if cached is None:
        cached = frozenset(
            Permission.objects.filter(roles__users=user).values_list('code', flat=True).distinct()
        )
        setattr(user, _CACHE_ATTR, cached)
    return cached


def clear_permission_cache(user):
    """Call after changing a user's roles within the same request."""
    user.__dict__.pop(_CACHE_ATTR, None)


def get_role_codes(user):
    if not getattr(user, 'is_authenticated', False):
        return []
    return sorted(user.roles.values_list('code', flat=True))
