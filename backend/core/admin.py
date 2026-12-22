"""Django admin pages (routed only when ADMIN_ENABLED, ADR-0005)."""
from django.contrib import admin

from audit.services.record import record_audit
from core.models import Company, Permission, Role, RolePermission, User, UserRole
from core.selectors.rbac import get_role_codes
from shared.admin_mixins import AuditedAdmin


@admin.register(Company)
class CompanyAdmin(AuditedAdmin):
    audit_name = 'COMPANY'
    audit_values = ('legal_name', 'eik', 'registered_address', 'default_currency', 'trainer_fee_percent', 'status')
    list_display = ('legal_name', 'eik', 'default_currency', 'status')
    list_filter = ('status',)
    search_fields = ('legal_name', 'eik')
    readonly_fields = ('id', 'created_at', 'updated_at')


class UserRoleInline(admin.TabularInline):
    model = UserRole
    extra = 0


@admin.register(User)
class UserAdmin(AuditedAdmin):
    audit_name = 'USER'
    audit_values = ('status',)
    list_display = ('email', 'full_name', 'company', 'status', 'last_login')
    list_filter = ('status', 'company')
    search_fields = ('email', 'full_name')
    inlines = [UserRoleInline]
    # The stored value is a hash; it's never edited directly.
    readonly_fields = ('id', 'password', 'password_changed_at', 'last_login', 'created_at', 'updated_at')
    fields = (
        'id', 'email', 'full_name', 'company', 'status',
        'failed_attempts', 'locked_until', 'session_valid_after', 'auth_subject',
        'password', 'password_changed_at', 'last_login', 'created_at', 'updated_at',
    )

    def has_add_permission(self, request):
        # The plain admin form would store the password unhashed. Create users
        # with `manage.py bootstrap_admin` (and later through user management).
        return False

    def save_related(self, request, form, formsets, change):
        before = get_role_codes(form.instance)
        super().save_related(request, form, formsets, change)
        after = get_role_codes(form.instance)
        if before != after:
            record_audit(actor=request.user, action='USER_ROLES_UPDATED', resource=form.instance,
                         before={'roles': before}, after={'roles': after}, metadata={'via': 'django_admin'})


class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    extra = 0


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ('code',)
    inlines = [RolePermissionInline]


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ('code',)
    search_fields = ('code',)
