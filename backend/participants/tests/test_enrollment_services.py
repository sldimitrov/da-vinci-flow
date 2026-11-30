import datetime
from decimal import Decimal

from django.test import TestCase

from audit.models import AuditEvent
from core.tests.helpers import make_company
from courses.tests.helpers import make_course
from participants.models import Enrollment
from participants.selectors.enrollments import blockers_for
from participants.services.enrollments import activate, create_enrollment, set_payment_plan, set_price
from participants.tests.helpers import make_admin, make_open_course, make_participant, make_payer
from shared.domain.errors import DomainError

D = Decimal


class PricingScenarioTests(TestCase):
    """Same course: 299 when paid at once, 316 when paid monthly (typed in per enrollment)."""

    def setUp(self):
        self.user = make_admin()
        self.course = make_open_course(self.user, start_date=datetime.date(2026, 11, 2),
                                       end_date=datetime.date(2027, 2, 26))

    def enroll(self, **names):
        participant = make_participant(self.user, **names)
        return create_enrollment(user=self.user, course_id=self.course.id, participant_id=participant.id)

    def test_one_time_299(self):
        enrollment = self.enroll(first_name='Ана')
        set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('299.00'))
        enrollment = set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='ONE_TIME')

        plan = enrollment.payment_plan
        self.assertEqual((plan.plan_type, plan.total_amount), ('ONE_TIME', D('299.00')))
        self.assertEqual([(i.due_date, i.amount) for i in plan.installments.all()],
                         [(datetime.date(2026, 11, 2), D('299.00'))])

    def test_monthly_316_proposed_then_customised(self):
        enrollment = self.enroll(first_name='Борис')
        set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('316.00'))

        enrollment = set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='INSTALLMENTS')
        self.assertEqual(enrollment.payment_plan.plan_type, 'FIXED_INSTALLMENTS')
        self.assertEqual([i.amount for i in enrollment.payment_plan.installments.all()], [D('79.00')] * 4)

        # Flexible: the admin changes the split to 2 bigger payments.
        enrollment = set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='INSTALLMENTS', installments=[
            {'due_date': datetime.date(2026, 11, 2), 'amount': D('200.00')},
            {'due_date': datetime.date(2026, 12, 2), 'amount': D('116.00')},
        ])
        self.assertEqual(enrollment.payment_plan.plan_type, 'CUSTOM')
        self.assertEqual(enrollment.payment_plan.installments.count(), 2)

    def test_discount_reduces_the_agreed_price(self):
        enrollment = self.enroll()
        enrollment = set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('316.00'),
                               discount_amount=D('16.00'))

        self.assertEqual(enrollment.agreed_price, D('300.00'))

    def test_installments_must_add_up(self):
        enrollment = self.enroll()
        set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('316.00'))

        with self.assertRaises(DomainError) as error:
            set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='INSTALLMENTS', installments=[
                {'due_date': datetime.date(2026, 11, 2), 'amount': D('100.00')},
            ])
        self.assertEqual(error.exception.code, 'PLAN_TOTAL_MISMATCH')

    def test_changing_the_price_drops_the_plan(self):
        enrollment = self.enroll()
        set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('299.00'))
        set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='ONE_TIME')

        enrollment = set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('316.00'))

        self.assertFalse(hasattr(enrollment, 'payment_plan') and Enrollment.objects.get(pk=enrollment.pk).payment_plan)


class EnrollmentFlowTests(TestCase):
    def setUp(self):
        self.user = make_admin()
        self.course = make_open_course(self.user)
        self.participant = make_participant(self.user)

    def test_full_flow_with_audit(self):
        enrollment = create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id)
        self.assertEqual((enrollment.status, enrollment.code), ('DRAFT', 'ENR-2026-0001'))
        self.assertEqual(blockers_for(enrollment), ['PRICE_MISSING', 'PAYMENT_PLAN_MISSING'])

        set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('299.00'))
        set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='ONE_TIME')
        enrollment = activate(user=self.user, enrollment_id=enrollment.id)

        self.assertEqual(enrollment.status, 'ACTIVE')
        actions = list(AuditEvent.objects.filter(resource_type='Enrollment').order_by('occurred_at')
                       .values_list('action', flat=True))
        self.assertEqual(actions, ['ENROLLMENT_CREATED', 'ENROLLMENT_PRICE_SET', 'ENROLLMENT_PAYMENT_PLAN_SET',
                                   'ENROLLMENT_ACTIVATED'])

    def test_activation_is_refused_until_ready(self):
        enrollment = create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id)

        with self.assertRaises(DomainError) as error:
            activate(user=self.user, enrollment_id=enrollment.id)
        self.assertEqual(error.exception.details['blockers'], ['PRICE_MISSING', 'PAYMENT_PLAN_MISSING'])

    def test_active_enrollment_can_no_longer_be_changed(self):
        enrollment = create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id)
        set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('299.00'))
        set_payment_plan(user=self.user, enrollment_id=enrollment.id, option='ONE_TIME')
        activate(user=self.user, enrollment_id=enrollment.id)

        with self.assertRaises(DomainError) as error:
            set_price(user=self.user, enrollment_id=enrollment.id, list_price=D('1.00'))
        self.assertEqual(error.exception.code, 'ENROLLMENT_NOT_DRAFT')

    def test_parent_as_payer(self):
        parent = make_payer(self.user)

        enrollment = create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id,
                                       payer_mode='EXTERNAL', payer_id=parent.id)

        self.assertEqual(enrollment.payer, parent)

    def test_external_payer_is_required_for_external_mode(self):
        with self.assertRaises(DomainError) as error:
            create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id,
                              payer_mode='EXTERNAL')
        self.assertEqual(error.exception.code, 'PAYER_REQUIRED')

    def test_no_double_enrollment(self):
        create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id)

        with self.assertRaises(DomainError) as error:
            create_enrollment(user=self.user, course_id=self.course.id, participant_id=self.participant.id)
        self.assertEqual(error.exception.code, 'ALREADY_ENROLLED')

    def test_course_must_accept_enrollments(self):
        draft_course = make_course(self.user)

        with self.assertRaises(DomainError) as error:
            create_enrollment(user=self.user, course_id=draft_course.id, participant_id=self.participant.id)
        self.assertEqual(error.exception.code, 'COURSE_NOT_OPEN')

    def test_other_companies_data_is_not_found(self):
        stranger = make_admin(company=make_company())

        with self.assertRaises(DomainError) as error:
            create_enrollment(user=stranger, course_id=self.course.id, participant_id=self.participant.id)
        self.assertEqual(error.exception.http_status, 404)
