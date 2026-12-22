"""Django admin (ADR-0005). Courses can be added and edited here; status changes still go
through the service (the app's buttons)."""
from django.contrib import admin

from courses.admin_forms import CourseAdminForm
from courses.models import Course
from shared.admin_mixins import CompanyScopedAdmin
from trainers.models import TrainerAssignment
from trainers.services.assignments import assignments_follow_course_dates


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
    audit_name = 'COURSE'
    audit_values = ('catalog_code', 'name', 'start_date', 'end_date', 'standard_price', 'currency', 'notes')
    form = CourseAdminForm
    exclude = None  # the form lists its fields
    list_display = ('code', 'catalog_code', 'name', 'start_date', 'end_date', 'standard_price', 'currency', 'status')
    list_filter = ('status',)
    search_fields = ('code', 'catalog_code', 'name')
    date_hierarchy = 'start_date'
    inlines = [TrainerAssignmentInline]

    def code_year(self, obj):
        # Same as courses.services.courses.create_course.
        return obj.start_date.year

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if change and {'start_date', 'end_date'} & set(form.changed_data):
            moved = assignments_follow_course_dates(user=request.user, course=obj, old=form.old_dates,
                                                    new=(obj.start_date, obj.end_date))
            if moved:
                self.message_user(request, f'Преместени възлагания с новите дати: '
                                           f'{", ".join(a.code for a in moved)}.')
