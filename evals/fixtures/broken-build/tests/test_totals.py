import sys
import unittest
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from invoice.totals import invoice_total, line_total  # noqa: E402


class TotalsTest(unittest.TestCase):
    def test_line_total(self):
        self.assertEqual(line_total(3, Decimal("2.50")), Decimal("7.50"))

    def test_invoice_total_with_tax(self):
        self.assertEqual(invoice_total([(2, Decimal("10.00"))], Decimal("0.20")), Decimal("24.00"))


if __name__ == "__main__":
    unittest.main()
