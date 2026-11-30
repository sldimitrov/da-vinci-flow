"""Seed the baseline roles and permissions (spec 06 §4, spec 07 §16.5).

The lists are written out here on purpose instead of imported from core.rbac:
a migration must keep doing exactly what it did when it was first applied
(spec 07 MIG-08). core/tests/test_rbac.py checks they still match core.rbac.
Later changes are new, additive migrations.
"""
from django.db import migrations

PERMISSIONS = [
    'ACCOUNTING_APPROVE', 'ASSIGNMENT_WRITE', 'AUDIT_READ', 'CALCULATION_APPROVE', 'CALCULATION_RUN',
    'COMPLIANCE_EXPORT', 'COMPLIANCE_READ', 'COMPLIANCE_WRITE', 'CONTRACT_APPROVE', 'COURSE_ARCHIVE',
    'COURSE_READ', 'COURSE_WRITE', 'EXPORT_APPROVE', 'EXPORT_GENERATE', 'PARTICIPANT_READ',
    'PARTICIPANT_WRITE', 'PAYMENT_ALLOCATE', 'PAYOUT_CONFIRM', 'REFUND_APPROVE', 'REPORT_VIEW',
    'SETTINGS_WRITE', 'TRAINER_READ', 'TRAINER_WRITE', 'USER_ADMIN',
]

ROLE_PERMISSIONS = {
    'ACCOUNTANT': [
        'ACCOUNTING_APPROVE', 'AUDIT_READ', 'CALCULATION_APPROVE', 'CALCULATION_RUN',
        'COMPLIANCE_EXPORT', 'COMPLIANCE_READ', 'COMPLIANCE_WRITE', 'COURSE_READ',
        'EXPORT_APPROVE', 'EXPORT_GENERATE', 'PARTICIPANT_READ', 'PAYMENT_ALLOCATE',
        'PAYOUT_CONFIRM', 'REFUND_APPROVE', 'REPORT_VIEW', 'TRAINER_READ',
    ],
    'ADMIN': [
        'ASSIGNMENT_WRITE', 'AUDIT_READ', 'COMPLIANCE_READ', 'COMPLIANCE_WRITE',
        'CONTRACT_APPROVE', 'COURSE_ARCHIVE', 'COURSE_READ', 'COURSE_WRITE', 'PARTICIPANT_READ',
        'PARTICIPANT_WRITE', 'PAYMENT_ALLOCATE', 'PAYOUT_CONFIRM', 'REFUND_APPROVE',
        'REPORT_VIEW', 'SETTINGS_WRITE', 'TRAINER_READ', 'TRAINER_WRITE', 'USER_ADMIN',
    ],
}


def seed(apps, schema_editor):
    Permission = apps.get_model('core', 'Permission')
    Role = apps.get_model('core', 'Role')
    RolePermission = apps.get_model('core', 'RolePermission')

    # get_or_create: safe to run again (idempotent, MIG-08).
    permissions = {code: Permission.objects.get_or_create(code=code)[0] for code in PERMISSIONS}
    for role_code, codes in ROLE_PERMISSIONS.items():
        role = Role.objects.get_or_create(code=role_code)[0]
        for code in codes:
            RolePermission.objects.get_or_create(role=role, permission=permissions[code])


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0002_roles_permissions'),
    ]

    operations = [
        # Reverse is a no-op: removing reference data could orphan user roles.
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
