"""Admin form for a trainer: the same personal-number and IBAN checks as trainers.services.trainers."""
from django import forms

from trainers.domain.identity import iban_error, normalize, personal_id_error
from trainers.models import Trainer


class TrainerAdminForm(forms.ModelForm):
    # Set by TrainerAdmin.get_form: the signed-in user's company, for the duplicate check.
    company = None

    class Meta:
        model = Trainer
        fields = ('first_name', 'middle_name', 'last_name', 'address', 'email', 'phone',
                  'personal_id_type', 'personal_id', 'payout_iban', 'birth_date')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Required for new trainers (decided 2026-10-24); old rows may still lack them.
        for name in ('personal_id_type', 'personal_id', 'payout_iban'):
            self.fields[name].required = True

    def clean_personal_id(self):
        return normalize(self.cleaned_data.get('personal_id') or '')

    def clean_payout_iban(self):
        value = normalize(self.cleaned_data.get('payout_iban') or '')
        if error := iban_error(value):
            raise forms.ValidationError(f'Невалиден IBAN ({error}).')
        return value

    def clean(self):
        cleaned = super().clean()
        id_type, personal_id = cleaned.get('personal_id_type'), cleaned.get('personal_id')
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
