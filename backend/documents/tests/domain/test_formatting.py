import datetime
from decimal import Decimal

from django.test import SimpleTestCase

from documents.domain.formatting import document_date, document_money


class DocumentFormattingTests(SimpleTestCase):
    def test_money(self):
        for amount, text in [(Decimal('1200'), '1 200,00'), (Decimal('299.5'), '299,50'),
                             (Decimal('1234567.005'), '1 234 567,01'), (Decimal('0'), '0,00')]:
            with self.subTest(amount=amount):
                self.assertEqual(document_money(amount), text)

    def test_date_or_the_form_blank(self):
        self.assertEqual(document_date(datetime.date(2026, 11, 2)), '02.11.2026')
        self.assertEqual(document_date(None), '__.__.20__')
