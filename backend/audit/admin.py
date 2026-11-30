"""Read-only view of the audit trail in Django admin (local development only)."""
from django.contrib import admin

from audit.models import AuditEvent


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ('occurred_at', 'action', 'resource_type', 'resource_id', 'actor_type', 'actor_id', 'request_id')
    list_filter = ('action', 'resource_type', 'actor_type')
    search_fields = ('resource_id', 'actor_id', 'request_id')

    # Append-only: nobody adds, edits or deletes audit events here.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
