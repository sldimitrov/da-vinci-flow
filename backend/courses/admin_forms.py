"""Admin form for a course: new dates must still contain the course's assignments."""
from django import forms

from courses.models import Course
from trainers.services.assignments import assignment_course_dates_conflicts


class CourseAdminForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ('catalog_code', 'name', 'start_date', 'end_date', 'standard_price', 'currency', 'notes')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Validation writes the new values onto the instance, so remember the saved ones now.
        self.old_dates = (self.instance.start_date, self.instance.end_date)

    def clean(self):
        cleaned = super().clean()
        start, end = cleaned.get('start_date'), cleaned.get('end_date')
        if not (start and end):
            return cleaned
        if end < start:
            self.add_error('end_date', 'Краят не може да е преди началото.')
        elif not self.instance._state.adding and (start, end) != self.old_dates:
            conflicts = assignment_course_dates_conflicts(course=self.instance, old=self.old_dates, new=(start, end))
            if conflicts:
                self.add_error(None, f'Тези възлагания остават извън новите дати: {", ".join(conflicts)}. '
                                     f'Първо променете техния период.')
        return cleaned
