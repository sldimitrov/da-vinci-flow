"""Base classes for the Django admin pages. Admin is routed in local development only
(ADR-0001 decision 9) and edits there bypass the services, so they are not audited.

- Workflow fields (status, lock_version, codes, created/updated by) are never editable:
  status changes go through the service commands (AGENTS.md, spec 07).
- Nothing is deleted from the admin: the foreign keys PROTECT the history.
"""
from django.contrib import admin
from django.utils import timezone

from core.services.codes import next_code

AUDIT_FIELDS = ('code', 'status', 'created_at', 'created_by', 'updated_at', 'updated_by', 'lock_version')


class CompanyScopedAdmin(admin.ModelAdmin):
    """Editable master data of the signed-in user's company.

    On add: company and created_by come from the signed-in user, the code from the
    business counter (same as the create services). On change: updated_by/updated_at
    are set and lock_version is bumped, so an open form in the app gets a 409.
    """

    code_prefix: str = ''
    exclude = ('company',)

    def get_readonly_fields(self, request, obj=None):
        own = [f.name for f in self.model._meta.fields]
        return tuple(name for name in AUDIT_FIELDS if name in own) + tuple(super().get_readonly_fields(request, obj))

    def get_queryset(self, request):
        return super().get_queryset(request).filter(company=request.user.company)

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        related = db_field.related_model
        if any(f.name == 'company' for f in related._meta.fields):
            kwargs['queryset'] = related.objects.filter(company=request.user.company)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def code_year(self, obj):
        """The year in the code; None = this year."""
        return None

    def save_model(self, request, obj, form, change):
        user = request.user
        if change:
            obj.updated_by = user
            obj.updated_at = timezone.now()
            if hasattr(obj, 'lock_version'):
                obj.lock_version += 1
        else:
            obj.company = user.company
            obj.created_by = user
            obj.code = next_code(user.company, self.code_prefix, year=self.code_year(obj))
        super().save_model(request, obj, form, change)

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyAdmin(admin.ModelAdmin):
    """Financial and workflow records (calculations, contracts, payments...): view only."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ReadOnlyInline(admin.TabularInline):
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False
