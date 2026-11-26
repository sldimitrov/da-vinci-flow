"""Django admin (local development only, ADR-0001 decision 9). Courses can be added and
edited here; status changes still go through the service (the app's buttons)."""
from django.contrib import admin

from courses.models import Course
from shared.admin_mixins import CompanyScopedAdmin
from trainers.models import TrainerAssignment


class TrainerAssignmentInline(admin.TabularInline):
    model = TrainerAssignment
    fields = ('code', 'trainer', 'status', 'service_start_date', 'service_end_date', 'fee_share_percent')
    readonly_fields = fields
    extra = 0
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Course)
class CourseAdmin(CompanyScopedAdmin):
    code_prefix = 'CRS'
    list_display = ('code', 'name', 'start_date', 'end_date', 'standard_price', 'currency', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'name')
    date_hierarchy = 'start_date'
    inlines = [TrainerAssignmentInline]

    def code_year(self, obj):
        # Same as courses.services.courses.create_course.
        return obj.start_date.year
