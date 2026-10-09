"""Django admin (local development only). Courses are read-only here: create
and status changes go through the service, so they're audited."""
from django.contrib import admin

from courses.models import Course


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'start_date', 'end_date', 'status', 'company')
    list_filter = ('status', 'company')
    search_fields = ('code', 'name')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
