from django.test import SimpleTestCase

from core.rbac import ROLE_PERMISSIONS, Perm, RoleCode
from courses.domain.status_flow import TRANSITIONS, CourseStatus, allowed_actions

ADMIN = set(ROLE_PERMISSIONS[RoleCode.ADMIN])
ACCOUNTANT = set(ROLE_PERMISSIONS[RoleCode.ACCOUNTANT])
S = CourseStatus


class StatusFlowTests(SimpleTestCase):
    """The flow decided on 2026-10-09: forward only, cancel only before the course starts."""

    def test_transitions_match_the_decided_flow(self):
        flow = {a: (sorted(t.from_statuses), t.to_status) for a, t in TRANSITIONS.items()}
        self.assertEqual(flow, {
            'open': ([S.DRAFT], S.OPEN),
            'start': ([S.OPEN], S.ACTIVE),
            'complete': ([S.ACTIVE], S.COMPLETED),
            'cancel': ([S.DRAFT, S.OPEN], S.CANCELLED),
            'archive': ([S.CANCELLED, S.COMPLETED], S.ARCHIVED),
        })

    def test_actions_offered_to_an_admin_per_status(self):
        expected = {
            S.DRAFT: ['open', 'cancel'],
            S.OPEN: ['start', 'cancel'],
            S.ACTIVE: ['complete'],          # a running course can't be cancelled
            S.COMPLETED: ['archive'],
            S.CANCELLED: ['archive'],
            S.ARCHIVED: [],                  # end of the line, no going back
        }
        for status, actions in expected.items():
            with self.subTest(status=status):
                self.assertEqual(allowed_actions(status, ADMIN), actions)

    def test_only_cancel_requires_a_reason(self):
        self.assertEqual([a for a, t in TRANSITIONS.items() if t.requires_reason], ['cancel'])

    def test_archive_needs_its_own_permission(self):
        self.assertEqual(TRANSITIONS['archive'].permission, Perm.COURSE_ARCHIVE)
        self.assertEqual(allowed_actions(S.COMPLETED, {Perm.COURSE_WRITE}), [])

    def test_accountant_can_read_but_not_change_courses(self):
        for status in S.values:
            self.assertEqual(allowed_actions(status, ACCOUNTANT), [])
