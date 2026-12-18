import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shop.pricing import order_total  # noqa: E402


class PricingTest(unittest.TestCase):
    def test_total(self):
        self.assertEqual(order_total([10.0, 5.5]), 15.5)


if __name__ == "__main__":
    unittest.main()
