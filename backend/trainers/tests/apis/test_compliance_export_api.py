"""GET /compliance/export: D1 / D6 for the fees paid in a month, full ЕГН, audited (UC-B9)."""
import datetime
from decimal import Decimal
from io import BytesIO

from django.test import TestCase
from openpyxl import load_workbook

from audit.models import AuditEvent
from core.tests.helpers import make_user
from trainers.services.assignments import assignment_contract_prepare, assignment_mark_paid, contract_sign
from trainers.services.calculations import calculation_approve, calculation_create
from trainers.tests.helpers import make_accepted, make_accountant, make_admin, today_is, use_legal_rules

PAYMENT_DATE = datetime.date(2027, 3, 16)
URL = '/api/v1/compliance/export'


def workbook(response):
    return load_workbook(BytesIO(response.content))


def rows(sheet):
    return [[cell.value for cell in row] for row in sheet.iter_rows()]


def money(whole, cents):
    return Decimal(f'{whole}.{cents}')


def approve(user, assignment, *, gross='8000.00', payment_date=PAYMENT_DATE, approved=True):
    accountant = make_accountant(user.company)
    calculation = calculation_create(user=accountant, assignment_id=assignment.id, gross_override=Decimal(gross),
                                     override_reason='Сума за теста', planned_payment_date=payment_date)
    if approved:
        calculation = calculation_approve(user=accountant, calculation_id=calculation.id)
    return calculation


def pay(user, assignment, *, paid_on=PAYMENT_DATE):
    """Contract signed, then the fee marked paid (ADR-0004): only paid fees are in the files."""
    contract = assignment_contract_prepare(user=user, assignment_id=assignment.id, payment_due_days=14)
    contract_sign(user=make_accountant(user.company), contract_id=contract.id)
    with today_is(paid_on):
        assignment_mark_paid(user=user, assignment_id=assignment.id, paid_on=paid_on)


class ComplianceExportApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        use_legal_rules(self.admin)
        self.assignment = make_accepted(self.admin)
        self.calculation = approve(self.admin, self.assignment)
        pay(self.admin, self.assignment)
        # 8000 over the service months is above the minimum wage, so contributions are due.
        self.assertGreater(self.calculation.employee_contributions, 0)
        self.client.force_login(self.admin)

    def test_d1_is_the_official_form_for_the_last_service_month(self):
        later = make_accepted(self.admin)
        approve(self.admin, later, payment_date=datetime.date(2027, 4, 1))
        pay(self.admin, later, paid_on=datetime.date(2027, 4, 1))                                 # another month
        approve(self.admin, make_accepted(self.admin))                                            # not paid yet
        approve(self.admin, make_accepted(self.admin), approved=False)                           # a draft
        other = make_admin()
        use_legal_rules(other)
        foreign = make_accepted(other)
        approve(other, foreign)
        pay(other, foreign)                                                                       # another company

        response = self.client.get(URL, {'report_type': 'D1', 'month': '2027-03'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="D1_2027-03.xlsx"')
        book = workbook(response)
        last = datetime.date.fromisoformat(self.calculation.details_snapshot['net']['months'][-1]['month'])
        self.assertEqual(book.sheetnames, [f'D1 {self.assignment.trainer.last_name} {last:%m.%Y}'[:31], 'Данни'])
        form = book.worksheets[0]
        self.assertEqual(form['F3'].value, 'НАЦИОНАЛНА АГЕНЦИЯ ЗА ПРИХОДИТЕ')
        egn = ''.join(form[f'{c}8'].value for c in ('U', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB', 'AC', 'AD'))
        self.assertEqual(egn, self.assignment.trainer.personal_id)
        self.assertEqual(money(form['Y22'].value, form['AB22'].value), self.calculation.insurable_base)
        person = (money(form['AM22'].value, form['AP22'].value) + money(form['AM34'].value, form['AP34'].value)
                  + money(form['AZ22'].value, form['BC22'].value))
        self.assertEqual(person, self.calculation.employee_contributions)
        header, *data = rows(book['Данни'])
        self.assertEqual(len(data), 1)
        self.assertEqual(dict(zip(header, data[0]))['Възлагане'], self.assignment.code)

    def test_d6_matches_the_approved_contributions(self):
        response = self.client.get(URL, {'report_type': 'D6', 'month': '2027-03'})

        book = workbook(response)
        self.assertEqual(book.sheetnames, ['D6', 'Данни'])
        form = book['D6']
        self.assertEqual(form['K8'].value, self.admin.company.legal_name)
        total = sum(Decimal(form[f'N{row}'].value) for row in (16, 20, 24))
        self.assertEqual(total, self.calculation.employee_contributions + self.calculation.employer_contributions)
        self.assertEqual(form['U13'].value, '4')                                                 # 8. Вид плащане
        self.assertEqual(''.join(form[f'{c}33'].value for c in ('N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U')),
                         '31032027')                                                              # 18. end of March

    def test_an_unpaid_fee_is_not_in_the_files(self):
        approve(self.admin, make_accepted(self.admin), payment_date=datetime.date(2027, 5, 10))

        response = self.client.get(URL, {'report_type': 'D1', 'month': '2027-05'})

        self.assertEqual(workbook(response).sheetnames, ['D1', 'Данни'])   # the blank form only

    def test_the_download_is_audited_without_personal_data(self):
        self.client.get(URL, {'report_type': 'D1', 'month': '2027-03'})

        event = AuditEvent.objects.get(action='EXPORT_DOWNLOADED')
        self.assertEqual(event.metadata_json, {'export_type': 'COMPLIANCE_D1', 'filters': ['month', 'report_type'],
                                               'row_count': 1})
        self.assertNotIn(self.assignment.trainer.personal_id, str(event.metadata_json))

    def test_accountant_can_export(self):
        self.client.force_login(make_accountant(self.admin.company))
        self.assertEqual(self.client.get(URL, {'report_type': 'D6', 'month': '2027-03'}).status_code, 200)

    def test_needs_compliance_read_and_valid_filters(self):
        self.assertEqual(self.client.get(URL, {'report_type': 'D9', 'month': '2027-03'}).status_code, 422)
        self.assertEqual(self.client.get(URL, {'report_type': 'D1', 'month': '2027-13'}).status_code, 422)
        self.assertEqual(self.client.get(URL, {'report_type': 'D1'}).status_code, 422)
        self.client.force_login(make_user(company=self.admin.company))
        self.assertEqual(self.client.get(URL, {'report_type': 'D1', 'month': '2027-03'}).status_code, 403)


class ComplianceExportPreviewApiTests(TestCase):
    """GET /compliance/export/preview: the fees the export will include, no personal number, not audited."""

    PREVIEW_URL = f'{URL}/preview'

    def setUp(self):
        self.admin = make_admin()
        use_legal_rules(self.admin)
        self.assignment = make_accepted(self.admin)
        self.calculation = approve(self.admin, self.assignment)
        pay(self.admin, self.assignment)
        self.client.force_login(self.admin)

    def test_lists_the_paid_fees_and_the_unpaid_ones_as_a_forecast(self):
        approve(self.admin, make_accepted(self.admin), payment_date=datetime.date(2027, 4, 1))   # another month
        approve(self.admin, make_accepted(self.admin), approved=False)                           # a draft
        unpaid = make_accepted(self.admin)
        unpaid_calculation = approve(self.admin, unpaid, payment_date=datetime.date(2027, 3, 20))

        response = self.client.get(self.PREVIEW_URL, {'month': '2027-03'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        last = self.calculation.details_snapshot['net']['months'][-1]['month']
        rows = {row['assignment_code']: row for row in body['rows']}
        self.assertEqual(rows[self.assignment.code], {
            'assignment_code': self.assignment.code, 'course_name': self.assignment.course.name,
            'trainer_name': self.assignment.trainer.full_name, 'service_months': [last],
            'payment_date': PAYMENT_DATE.isoformat(), 'contract_signed': True,
            'calculation_version': self.calculation.version_no, 'assignment_status': 'PAID',
            'is_forecast': False, 'in_d1': True,
        })
        self.assertEqual((rows[unpaid.code]['is_forecast'], rows[unpaid.code]['payment_date']),
                         (True, unpaid_calculation.planned_payment_date.isoformat()))
        self.assertEqual(len(rows), 2)
        self.assertEqual((body['d1_form_count'], body['d6_column_count']), (1, 1))   # the paid fee only
        self.assertNotIn(self.assignment.trainer.personal_id, response.content.decode())
        self.assertFalse(AuditEvent.objects.filter(action='EXPORT_DOWNLOADED').exists())

    def test_empty_month(self):
        body = self.client.get(self.PREVIEW_URL, {'month': '2027-05'}).json()

        self.assertEqual(body, {'rows': [], 'd1_form_count': 0, 'd6_column_count': 0})

    def test_needs_compliance_read_and_a_valid_month(self):
        self.assertEqual(self.client.get(self.PREVIEW_URL, {'month': '2027-13'}).status_code, 422)
        self.client.force_login(make_user(company=self.admin.company))
        self.assertEqual(self.client.get(self.PREVIEW_URL, {'month': '2027-03'}).status_code, 403)
