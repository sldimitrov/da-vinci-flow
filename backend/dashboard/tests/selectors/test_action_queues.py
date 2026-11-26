import datetime
from decimal import Decimal

from django.test import TestCase

from core.rbac import RoleCode
from core.services.rbac import assign_roles
from core.tests.helpers import make_user
from dashboard.selectors.action_queues import Money, action_queues_get
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.tests.helpers import make_open_course, make_participant
from trainers.tests.helpers import (
    make_accepted,
    make_admin,
    make_assignment,
    make_calculated,
    make_completed,
    make_contract_ready,
)

TODAY = datetime.date(2026, 12, 15)


class ActionQueuesTests(TestCase):
    def setUp(self):
        self.user = make_admin()

    def enroll(self, *, activate_it=True):
        course = make_open_course(self.user, start_date=datetime.date(2026, 11, 2), end_date=datetime.date(2027, 2, 26))
        enrollment = create_enrollment(user=self.user, course_id=course.id,
                                       participant_id=make_participant(self.user).id)
        if activate_it:
            set_price(user=self.user, enrollment_id=enrollment.id, list_price=Decimal('316.00'))
            set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='INSTALLMENTS')
            activate(user=self.user, enrollment_id=enrollment.id)
        return enrollment

    def test_enrollment_queues(self):
        self.enroll()                    # Nov and Dec installments (79.00 each) are overdue on TODAY
        self.enroll(activate_it=False)   # a draft

        queues = action_queues_get(user=self.user, today=TODAY).enrollments

        self.assertEqual((queues.overdue_count, queues.draft_count, queues.active_count), (1, 1, 1))
        self.assertEqual(queues.overdue_amounts, [Money('EUR', Decimal('158.00'))])

    def test_assignment_queues(self):
        make_assignment(self.user)       # the default course started on 2026-11-02: can be activated
        make_completed(self.user)
        make_accepted(self.user)
        make_calculated(self.user)
        make_contract_ready(self.user)

        queues = action_queues_get(user=self.user, today=TODAY).assignments

        self.assertEqual((queues.to_activate_count, queues.to_complete_count, queues.to_accept_count,
                          queues.to_calculate_count, queues.contract_to_prepare_count, queues.contract_to_sign_count),
                         (1, 0, 1, 1, 1, 1))

    def test_blocks_follow_permissions(self):
        reader = make_user(company=self.user.company)
        assign_roles(reader, [RoleCode.ACCOUNTANT])

        queues = action_queues_get(user=reader, today=TODAY)

        self.assertIsNotNone(queues.enrollments)
        self.assertEqual(action_queues_get(user=make_user(company=self.user.company), today=TODAY).courses, None)
