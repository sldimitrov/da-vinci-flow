"""Versioned legal rule sets: drafts are edited, the accountant activates, active rows never change."""
import datetime

from django.test import TestCase

from audit.models import AuditEvent
from courses.tests.helpers import make_admin
from legal.models import LegalRuleSet
from legal.selectors.rule_sets import rule_set_ref_for
from legal.services.rule_sets import rule_set_activate, rule_set_create_version, rule_set_update
from shared.domain.errors import DomainError
from trainers.tests.helpers import make_accountant


class RuleSetTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        self.accountant = make_accountant(self.admin.company)
        self.january = LegalRuleSet.objects.get(code='BG-CIVIL-2026-01')
        self.august = LegalRuleSet.objects.get(code='BG-CIVIL-2026-08')

    def activate(self, rule_set):
        return rule_set_activate(user=self.accountant, rule_set_id=rule_set.id)

    def test_the_seeded_2026_sets_are_drafts_until_the_accountant_activates_them(self):
        self.assertEqual({self.january.status, self.august.status}, {'DRAFT'})
        self.assertIsNone(rule_set_ref_for(day=datetime.date(2026, 9, 1)))

        self.activate(self.august)

        ref = rule_set_ref_for(day=datetime.date(2026, 9, 1))
        self.assertEqual((ref.code, ref.parameters.max_monthly_insurable_income), ('BG-CIVIL-2026-08', 2300))
        self.assertIsNone(rule_set_ref_for(day=datetime.date(2026, 7, 31)))  # January set still a draft
        self.assertEqual(AuditEvent.objects.get(action='LEGAL_RULE_ACTIVATED').metadata_json['checksum'],
                         self.august.checksum)

    def test_a_change_is_a_new_version_and_the_old_one_retires(self):
        self.activate(self.august)
        with self.assertRaises(DomainError) as error:
            rule_set_update(user=self.admin, rule_set_id=self.august.id, data={'source_notes': 'x'})
        self.assertEqual(error.exception.code, 'RULE_SET_LOCKED')

        draft = rule_set_create_version(user=self.admin, rule_set_id=self.august.id)
        updated = rule_set_update(user=self.admin, rule_set_id=draft.id,
                                  data={'parameters': {**draft.parameters, 'min_monthly_wage': '650.00'}})
        self.assertEqual((draft.version_no, updated.parameters['min_monthly_wage']), (2, '650.00'))
        self.assertNotEqual(updated.checksum, self.august.checksum)
        with self.assertRaises(DomainError) as error:
            rule_set_create_version(user=self.admin, rule_set_id=self.august.id)
        self.assertEqual(error.exception.code, 'RULE_SET_DRAFT_EXISTS')

        self.activate(updated)
        self.august.refresh_from_db()
        self.assertEqual((self.august.status, self.august.parameters['min_monthly_wage']), ('RETIRED', '620.20'))
        self.assertEqual(rule_set_ref_for(day=datetime.date(2026, 9, 1)).version_no, 2)

    def test_invalid_values_and_overlaps_are_refused(self):
        with self.assertRaises(DomainError) as error:
            rule_set_update(user=self.admin, rule_set_id=self.january.id,
                            data={'parameters': {**self.january.parameters, 'advance_tax_rate': '1.2'}})
        self.assertEqual((error.exception.code, list(error.exception.details['fields'])),
                         ('RULE_PARAMETERS_INVALID', ['advance_tax_rate']))

        self.activate(self.august)
        rule_set_update(user=self.admin, rule_set_id=self.january.id, data={'valid_to': datetime.date(2026, 8, 15)})
        with self.assertRaises(DomainError) as error:
            self.activate(self.january)
        self.assertEqual(error.exception.details['codes'], ['BG-CIVIL-2026-08'])
