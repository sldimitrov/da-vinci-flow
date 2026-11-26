"""Pension and reduced work capacity are no longer asked (team decision 2026-10-29): existing
declarations without an answer get "Не", as new ones do. Idempotent; only fills NULLs."""
from django.db import migrations


def fill_not_asked(apps, schema_editor):
    InsuranceDeclaration = apps.get_model('trainers', 'InsuranceDeclaration')
    InsuranceDeclaration.objects.filter(pensioner__isnull=True).update(pensioner=False)
    InsuranceDeclaration.objects.filter(reduced_work_capacity__isnull=True).update(reduced_work_capacity=False)


class Migration(migrations.Migration):

    dependencies = [
        ('trainers', '0004_trainer_identity'),
    ]

    operations = [
        migrations.RunPython(fill_not_asked, migrations.RunPython.noop),
    ]
