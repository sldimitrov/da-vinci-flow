"""Base classes for the Django admin pages (routed only when ADMIN_ENABLED, ADR-0005).

- Master data is editable, to fix mistakes. Every add and edit writes an audit event in the same
  transaction (Django wraps the admin's add/change views in transaction.atomic).

- Workflow fields (status, lock_version, codes, created/updated by) are never editable:
  status changes go through the service commands (AGENTS.md, spec 07).
- Nothing is deleted from the admin: the foreign keys PROTECT the history.
"""
from django.contrib import admin
from django.utils import timezone

from audit.services.record import record_audit, snapshot
from core.services.codes import next_code

AUDIT_FIELDS = ('code', 'status', 'created_at', 'created_by', 'updated_at', 'updated_by', 'lock_version')


class AuditedAdmin(admin.ModelAdmin):
    """Writes <audit_name>_CREATED / <audit_name>_UPDATED for each add and edit.

    The event always has the names of the changed fields. Old and new values are recorded only for
    `audit_values`: never list personal data there (spec 06 §10, spec 09).
    """

    audit_name: str = ''
    audit_values: tuple[str, ...] = ()

    def save_model(self, request, obj, form, change):
        values = [name for name in self.audit_values if not change or name in form.changed_data]
        before = snapshot(self.model.objects.get(pk=obj.pk), values) if change and values else None
        super().save_model(request, obj, form, change)
        if change and not form.changed_data:
            return
        record_audit(
            actor=request.user, action=f'{self.audit_name}_{"UPDATED" if change else "CREATED"}', resource=obj,
            company=getattr(obj, 'company', None) or request.user.company,
            before=before, after=snapshot(obj, values) if values else None,
            metadata={'via': 'django_admin', **({'changed_fields': list(form.changed_data)} if change else {})})


class CompanyScopedAdmin(AuditedAdmin):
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
