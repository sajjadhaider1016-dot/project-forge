import unittest

from pricing import apply_discount


class PricingTest(unittest.TestCase):
    def test_ten_percent(self):
        self.assertEqual(apply_discount(100.0, 10), 90.0)
