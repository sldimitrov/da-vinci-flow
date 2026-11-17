"""GET /compliance/export: D1 / D6 for a month of planned payments, full ЕГН, audited (UC-B9)."""
import datetime
from decimal import Decimal
from io import BytesIO

from django.test import TestCase
from openpyxl import load_workbook

from audit.models import AuditEvent
from core.tests.helpers import make_user
from trainers.services.calculations import calculation_approve, calculation_create
from trainers.tests.helpers import make_accepted, make_accountant, make_admin, use_legal_rules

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


class ComplianceExportApiTests(TestCase):
    def setUp(self):
        self.admin = make_admin()
        use_legal_rules(self.admin)
        self.assignment = make_accepted(self.admin)
        self.calculation = approve(self.admin, self.assignment)
        # 8000 over the service months is above the minimum wage, so contributions are due.
        self.assertGreater(self.calculation.employee_contributions, 0)
        self.client.force_login(self.admin)

    def test_d1_is_the_official_form_for_the_last_service_month(self):
        approve(self.admin, make_accepted(self.admin), payment_date=datetime.date(2027, 4, 1))   # another month
        approve(self.admin, make_accepted(self.admin), approved=False)                           # a draft
        other = make_admin()
        use_legal_rules(other)
        approve(other, make_accepted(other))                                                      # another company

        response = self.client.get(URL, {'report_type': 'D1', 'month': '2027-03'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Disposition'], 'attachment; filename="D1_2027-03.xlsx"')
        book = workbook(response)
        last = datetime.date.fromisoformat(self.calculation.details_snapshot['net']['months'][-1]['month'])
        self.assertEqual(book.sheetnames, [f'D1 {self.assignment.code} {last:%m.%Y}', 'Данни'])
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
        self.client.force_login(self.admin)

    def test_lists_the_same_fees_as_the_export(self):
        approve(self.admin, make_accepted(self.admin), payment_date=datetime.date(2027, 4, 1))   # another month
        approve(self.admin, make_accepted(self.admin), approved=False)                           # a draft

        response = self.client.get(self.PREVIEW_URL, {'month': '2027-03'})

        self.assertEqual(response.status_code, 200)
        body = response.json()
        last = self.calculation.details_snapshot['net']['months'][-1]['month']
        self.assertEqual(body['rows'], [{
            'assignment_code': self.assignment.code, 'course_name': self.assignment.course.name,
            'trainer_name': self.assignment.trainer.full_name, 'service_months': [last],
            'payment_date': PAYMENT_DATE.isoformat(), 'contract_signed': False,
            'calculation_version': self.calculation.version_no, 'assignment_status': 'CALCULATED',
        }])
        self.assertEqual((body['d1_form_count'], body['d6_column_count']), (1, 1))
        self.assertNotIn(self.assignment.trainer.personal_id, response.content.decode())
        self.assertFalse(AuditEvent.objects.filter(action='EXPORT_DOWNLOADED').exists())

    def test_empty_month(self):
        body = self.client.get(self.PREVIEW_URL, {'month': '2027-05'}).json()

        self.assertEqual(body, {'rows': [], 'd1_form_count': 0, 'd6_column_count': 0})

    def test_needs_compliance_read_and_a_valid_month(self):
        self.assertEqual(self.client.get(self.PREVIEW_URL, {'month': '2027-13'}).status_code, 422)
        self.client.force_login(make_user(company=self.admin.company))
        self.assertEqual(self.client.get(self.PREVIEW_URL, {'month': '2027-03'}).status_code, 403)
