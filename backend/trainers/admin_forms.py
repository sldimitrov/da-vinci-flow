"""Admin forms: the same checks as trainers.services.trainers and trainers.services.assignments."""
from django import forms

from trainers.domain.assignment_flow import period_errors
from trainers.domain.identity import iban_error, normalize, personal_id_error
from trainers.models import Trainer, TrainerAssignment


class TrainerAdminForm(forms.ModelForm):
    # Set by TrainerAdmin.get_form: the signed-in user's company, for the duplicate check.
    company = None

    class Meta:
        model = Trainer
        fields = ('first_name', 'middle_name', 'last_name', 'address', 'email', 'phone',
                  'personal_id_type', 'personal_id', 'payout_iban', 'birth_date')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Required for new trainers (decided 2026-10-24). A trainer that still lacks them can be edited
        # without filling them in, but a stored value can't be cleared.
        adding = self.instance._state.adding
        for name in ('personal_id_type', 'personal_id', 'payout_iban', 'address'):
            self.fields[name].required = adding or bool(getattr(self.instance, name))

    def clean_personal_id(self):
        return normalize(self.cleaned_data.get('personal_id') or '') or None

    def clean_payout_iban(self):
        value = normalize(self.cleaned_data.get('payout_iban') or '')
        if not value:
            return None
        if error := iban_error(value):
            raise forms.ValidationError(f'Невалиден IBAN ({error}).')
        return value

    def clean(self):
        cleaned = super().clean()
        id_type, personal_id = cleaned.get('personal_id_type'), cleaned.get('personal_id')
        if personal_id and not id_type and 'personal_id_type' not in self.errors:
            self.add_error('personal_id_type', 'Изберете ЕГН или ЛНЧ.')
        if id_type and personal_id:
            if error := personal_id_error(id_type, personal_id):
                self.add_error('personal_id', f'Невалиден ЕГН / ЛНЧ ({error}).')
            elif self.company is not None:
                others = Trainer.objects.filter(company=self.company, personal_id=personal_id)
                if self.instance.pk:
                    others = others.exclude(pk=self.instance.pk)
                if others.exists():
                    self.add_error('personal_id', 'Има обучител с този ЕГН / ЛНЧ.')
        return cleaned


class AssignmentAdminForm(forms.ModelForm):
    class Meta:
        model = TrainerAssignment
        fields = ('trainer', 'course', 'assignment_label', 'service_start_date', 'service_end_date',
                  'fee_share_percent', 'notes')

    def clean(self):
        cleaned = super().clean()
        # Read-only fields aren't in the form: take them from the saved assignment.
        course = cleaned.get('course') or (self.instance.course if self.instance.course_id else None)
        start, end = cleaned.get('service_start_date'), cleaned.get('service_end_date')
        if course and start and end and period_errors(
                course_start=course.start_date, course_end=course.end_date, start=start, end=end):
            self.add_error('service_end_date', f'Периодът трябва да е в рамките на курса '
                                               f'({course.start_date:%d.%m.%Y} – {course.end_date:%d.%m.%Y}).')
        return cleaned
