"""Django admin pages. Routed in local development only (ADR-0001 decision 9)."""
from django.contrib import admin

from core.models import Company, Permission, Role, RolePermission, User, UserRole


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('legal_name', 'eik', 'default_currency', 'status')
    list_filter = ('status',)
    search_fields = ('legal_name', 'eik')
    readonly_fields = ('id', 'created_at', 'updated_at')


class UserRoleInline(admin.TabularInline):
    model = UserRole
    extra = 0


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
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
