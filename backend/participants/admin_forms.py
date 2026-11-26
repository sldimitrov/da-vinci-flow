"""Admin form for an enrollment: the payer must match the payer mode (ck_enrollments__payer_matches_mode)."""
from django import forms

from participants.domain.choices import PayerMode
from participants.models import Enrollment


class EnrollmentAdminForm(forms.ModelForm):
    class Meta:
        model = Enrollment
        fields = ('course', 'participant', 'payer_mode', 'payer', 'invoice_requested')

    def clean(self):
        cleaned = super().clean()
        mode, payer = cleaned.get('payer_mode'), cleaned.get('payer')
        if mode == PayerMode.EXTERNAL and payer is None:
            self.add_error('payer', 'Изберете платец, когато плаща друг.')
        if mode == PayerMode.SELF and payer is not None:
            self.add_error('payer', 'Без платец, когато плаща курсистът.')
        return cleaned
