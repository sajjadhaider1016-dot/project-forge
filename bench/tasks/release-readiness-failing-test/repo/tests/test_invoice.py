import unittest
from decimal import Decimal

from invoice import total, with_tax


class InvoiceTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(total([(2, "1.50"), (1, "0.25")]), Decimal("3.25"))

    def test_rounding(self):
        self.assertEqual(total([(1, "0.125")]), Decimal("0.13"))

    def test_tax(self):
        self.assertEqual(with_tax(Decimal("10.00"), "0.2"), Decimal("12.00"))
