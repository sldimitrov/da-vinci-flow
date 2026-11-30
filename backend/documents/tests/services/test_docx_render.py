from io import BytesIO

from django.test import SimpleTestCase
from docx import Document

from documents.services.render import docx_render
from shared.domain.errors import DomainError
from trainers.selectors.contract_document import TEMPLATE_NAME

CONTEXT = {
    'company': {'legal_name': 'Тест & Син ЕООД', 'eik': '999000111', 'registered_address': 'ул. Тестова 1',
                'representative': 'Демо Представител', 'representative_title': 'Управител',
                'notification_email': 'office@example.test'},
    'trainer': {'full_name': 'Анна Белчева', 'address': 'ул. Шипка 12', 'contact': 'a@example.test',
                'personal_id': '8001020011', 'iban': 'BG97 TEST 9661 1100 0000 01'},
    'course': {'code': 'CRS-2026-0001', 'name': 'Python за деца'},
    'assignment': {'label': '—'},
    'period': {'start': '02.11.2026', 'end': '26.02.2027'},
    'contract': {'number': 'TAS-2026-0001/1', 'date': '__.__.20__', 'place': 'София', 'gross_fee': '1 200,00',
                 'currency': 'EUR',
                 'payment_due_days': '14'},
}


def text_of(content: bytes) -> str:
    document = Document(BytesIO(content))
    cells = [cell.text for table in document.tables for row in table.rows for cell in row.cells]
    return '\n'.join([p.text for p in document.paragraphs] + cells)


class DocxRenderTests(SimpleTestCase):
    def test_contract_template_is_filled(self):
        text = text_of(docx_render(template_name=TEMPLATE_NAME, context=CONTEXT))

        for expected in ('№ TAS-2026-0001/1', 'Анна Белчева', 'CRS-2026-0001', 'от 02.11.2026 г. до 26.02.2027 г.',
                         'Брутно възнаграждение: 1 200,00 EUR.', '14 календарни дни', '8001020011',
                         'BG97 TEST 9661 1100 0000 01', 'Демо Представител', 'Длъжност: Управител',
                         'г., в София, между:'):
            self.assertIn(expected, text)
        self.assertNotIn('{{', text)

    def test_special_characters_are_escaped_not_breaking_the_file(self):
        text = text_of(docx_render(template_name=TEMPLATE_NAME, context=CONTEXT))

        self.assertIn('Тест & Син ЕООД', text)

    def test_missing_data_fails_instead_of_printing_a_blank(self):
        context = {**CONTEXT, 'trainer': {'full_name': 'Анна Белчева'}}  # no address/contact

        with self.assertRaises(DomainError) as error:
            docx_render(template_name=TEMPLATE_NAME, context=context)
        self.assertEqual(error.exception.code, 'DOCUMENT_RENDER_FAILED')

    def test_unknown_template(self):
        with self.assertRaises(DomainError) as error:
            docx_render(template_name='nope.docx', context={})
        self.assertEqual(error.exception.code, 'DOCUMENT_TEMPLATE_MISSING')
