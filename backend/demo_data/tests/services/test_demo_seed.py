import datetime
from decimal import Decimal

from django.test import TestCase

from dashboard.selectors.action_queues import action_queues_get
from demo_data.services.seed import DemoAlreadySeeded, demo_seed
from participants.models import Enrollment
from trainers.models import InsuranceDeclaration, TrainerAssignment, TrainerContract

TODAY = datetime.date(2026, 10, 20)


class DemoSeedTests(TestCase):
    def setUp(self):
        self.summary = demo_seed(admin_email='demo@example.test', admin_password='Demo-password-42', today=TODAY)

    def test_creates_a_varied_demo_company(self):
        company = self.summary.company
        self.assertEqual((self.summary.courses, self.summary.enrollments, self.summary.assignments), (6, 24, 8))
        statuses = set(Enrollment.objects.filter(company=company).values_list('status', flat=True))
        self.assertEqual(statuses, {'DRAFT', 'ACTIVE', 'CLOSED'})
        steps = set(TrainerAssignment.objects.filter(company=company).values_list('status', flat=True))
        self.assertEqual(steps, {'DRAFT', 'ACTIVE', 'COMPLETED', 'ACCEPTED', 'CONTRACT_READY'})

    def test_confirmed_declarations_and_one_draft(self):
        statuses = sorted(InsuranceDeclaration.objects.filter(assignment__company=self.summary.company)
                          .values_list('status', flat=True))
        self.assertEqual(statuses, ['CONFIRMED', 'CONFIRMED', 'CONFIRMED', 'DRAFT'])

    def test_the_contract_fee_is_half_of_the_received_money_times_the_share(self):
        contract = TrainerContract.objects.get(assignment__company=self.summary.company)
        calculation = contract.fee_calculation

        self.assertGreater(calculation.revenue_received, 0)
        self.assertEqual((calculation.fee_percent, calculation.share_percent), (Decimal('50'), Decimal('70')))
        self.assertEqual(contract.gross_fee, (calculation.revenue_received * Decimal('0.35')).quantize(Decimal('0.01')))

    def test_every_dashboard_queue_has_something(self):
        queues = action_queues_get(user=self.summary.admin, today=TODAY)

        self.assertGreater(queues.enrollments.overdue_count, 0)
        self.assertEqual(queues.enrollments.draft_count, 2)
        a = queues.assignments
        self.assertEqual((a.to_activate_count, a.to_complete_count, a.to_accept_count, a.to_calculate_count,
                          a.contract_to_sign_count), (1, 1, 1, 1, 1))

    def test_runs_once(self):
        with self.assertRaises(DemoAlreadySeeded):
            demo_seed(admin_email='other@example.test', admin_password='x', today=TODAY)
