"""Roles and permissions (spec 07 §4.4). Global reference data, not per company."""
import uuid

from django.db import models


class Permission(models.Model):
    """One authorization unit, e.g. COURSE_WRITE. Endpoints check these."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=96)

    class Meta:
        db_table = 'permissions'
        constraints = [models.UniqueConstraint(fields=['code'], name='uq_permissions__code')]

    def __str__(self):
        return self.code


class Role(models.Model):
    """A bundle of permissions, e.g. ADMIN, ACCOUNTANT."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=64)
    permissions = models.ManyToManyField(Permission, through='RolePermission', related_name='roles')

    class Meta:
        db_table = 'roles'
        constraints = [models.UniqueConstraint(fields=['code'], name='uq_roles__code')]

    def __str__(self):
        return self.code


class RolePermission(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)

    class Meta:
        db_table = 'role_permissions'
        constraints = [
            models.UniqueConstraint(fields=['role', 'permission'], name='uq_role_permissions__role_permission'),
        ]


class UserRole(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey('core.User', on_delete=models.CASCADE)
    role = models.ForeignKey(Role, on_delete=models.CASCADE)

    class Meta:
        db_table = 'user_roles'
        constraints = [models.UniqueConstraint(fields=['user', 'role'], name='uq_user_roles__user_role')]
