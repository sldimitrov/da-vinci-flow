import datetime

from django.test import TestCase

from dashboard.selectors.action_queues import action_queues_get
from demo_data.services.seed import DemoAlreadySeeded, demo_seed
from participants.models import Enrollment
from trainers.models import InsuranceDeclaration, TrainerAssignment

TODAY = datetime.date(2026, 10, 20)


class DemoSeedTests(TestCase):
    def setUp(self):
        self.summary = demo_seed(admin_email='demo@example.test', admin_password='Demo-password-42', today=TODAY)

    def test_creates_a_varied_demo_company(self):
        company = self.summary.company
        self.assertEqual((self.summary.courses, self.summary.enrollments, self.summary.assignments), (6, 24, 6))
        statuses = set(Enrollment.objects.filter(company=company).values_list('status', flat=True))
        self.assertEqual(statuses, {'DRAFT', 'ACTIVE', 'CLOSED'})
        steps = set(TrainerAssignment.objects.filter(company=company).values_list('status', flat=True))
        self.assertEqual(steps, {'DRAFT', 'CONTRACT_READY', 'CONTRACTED', 'ACTIVE', 'COMPLETED'})

    def test_one_confirmed_and_one_draft_declaration(self):
        statuses = sorted(InsuranceDeclaration.objects.filter(assignment__company=self.summary.company)
                          .values_list('status', flat=True))
        self.assertEqual(statuses, ['CONFIRMED', 'DRAFT'])

    def test_every_dashboard_queue_has_something(self):
        queues = action_queues_get(user=self.summary.admin, today=TODAY)

        self.assertGreater(queues.enrollments.overdue_count, 0)
        self.assertEqual(queues.enrollments.draft_count, 2)
        self.assertEqual((queues.assignments.contract_to_sign_count, queues.assignments.to_activate_count,
                          queues.assignments.to_complete_count), (1, 1, 1))

    def test_runs_once(self):
        with self.assertRaises(DemoAlreadySeeded):
            demo_seed(admin_email='other@example.test', admin_password='x', today=TODAY)
