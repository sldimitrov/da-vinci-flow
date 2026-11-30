"""The 2026 civil-contract values as DRAFT rule sets (spec 11 §4; ADR-0003).

Values from spec 11 §4 and §22 (NRA/NSSI pages), checked against a public 2026 civil-contract
calculator (gotovdoc.bg) on 2026-11-03. They are DRAFT: the accountant reviews them (#14) and
activates them on the "Правни правила" screen. Written out here on purpose (not imported), so this
migration keeps doing exactly what it did when first applied; legal/tests checks the checksums.
"""
import hashlib
import json

from django.db import migrations

COMPONENTS = [
    {'code': 'DOO_PENSION', 'label': 'Фонд „Пенсии“', 'cohort': 'AFTER_1959',
     'person_rate': '0.0658', 'payer_rate': '0.0822'},
    {'code': 'DZPO_UPF', 'label': 'ДЗПО — УПФ', 'cohort': 'AFTER_1959',
     'person_rate': '0.022', 'payer_rate': '0.028'},
    {'code': 'HEALTH', 'label': 'Здравно осигуряване', 'cohort': 'ANY',
     'person_rate': '0.032', 'payer_rate': '0.048'},
]


def parameters(max_income):
    return {
        'recognized_expense_rate': '0.25',
        'advance_tax_rate': '0.10',
        'min_monthly_wage': '620.20',
        'max_monthly_insurable_income': max_income,
        'rounding': 'HALF_UP_CENT',
        'components': COMPONENTS,
    }


RULE_SETS = [
    ('BG-CIVIL-2026-01', '2026-01-01', '2026-07-31', parameters('2111.64')),
    ('BG-CIVIL-2026-08', '2026-08-01', '2026-12-31', parameters('2300.00')),
]

SOURCE_NOTES = (
    'НАП — граждански договор (25% НПР, 10% авансов данък, IV тримесечие): '
    'https://nra.bg/wps/portal/nra/taxes/godishen-danak-varhu-dohdite/grazhdanski-dogovor/\n'
    'НОИ — лица без трудови правоотношения (минимална заплата 620,20 €): '
    'https://www.noi.bg/osiguriteli/osiguryavane_osiguriteli/osiguryavane-na-litsata-raboteshti-bez-trudovi-pravootnosheniya/\n'
    'НОИ — максимален осигурителен доход от 01.08.2026: https://www.noi.bg/dohod01082026/\n'
    'НАП — вноски ДОО и здравно осигуряване (пенсии 14,8%, УПФ 5%, здравно 8%; родени след 1959 г.).\n'
    'Сверено с калкулатор за граждански договор 2026 (gotovdoc.bg) на 03.11.2026. '
    'Подлежи на проверка от счетоводителя (#14) преди активиране.'
)


def checksum(params):
    canonical = json.dumps(params, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def seed(apps, schema_editor):
    LegalRuleSet = apps.get_model('legal', 'LegalRuleSet')
    for code, valid_from, valid_to, params in RULE_SETS:
        if LegalRuleSet.objects.filter(code=code).exists():
            continue
        LegalRuleSet.objects.create(code=code, jurisdiction='BG', version_no=1, valid_from=valid_from,
                                    valid_to=valid_to, status='DRAFT', parameters=params,
                                    parameters_schema_version=1, source_notes=SOURCE_NOTES,
                                    checksum=checksum(params))


class Migration(migrations.Migration):

    dependencies = [
        ('legal', '0001_legal_rule_sets'),
    ]

    operations = [
        migrations.RunPython(seed, migrations.RunPython.noop),
    ]
