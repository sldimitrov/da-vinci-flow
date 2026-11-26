"""Permission checks for API views (spec 06 §4).

    class CourseListView(APIView):
        permission_classes = [Requires(Perm.COURSE_READ)]

Views check permission codes, never role names. Not being signed in is a 401,
signed in without the permission is a 403 (see shared.api.exceptions).
"""
from rest_framework.permissions import BasePermission

from core.selectors.rbac import get_permission_codes


def Requires(*codes):  # noqa: N802 (used like a class in permission_classes)
    """Permission class requiring a signed-in user with all of the given codes."""
    if not codes:
        raise ValueError('Requires() needs at least one permission code.')

    class _Requires(BasePermission):
        required = frozenset(codes)

        def has_permission(self, request, view):
            user = request.user
            return bool(user and user.is_authenticated) and self.required <= get_permission_codes(user)

    _Requires.__name__ = f'Requires({", ".join(codes)})'
    return _Requires
