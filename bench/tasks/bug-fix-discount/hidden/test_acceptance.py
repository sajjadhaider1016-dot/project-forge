import unittest

from pricing import apply_discount


class Acceptance(unittest.TestCase):
    def test_normal(self):
        self.assertEqual(apply_discount(100.0, 10), 90.0)
        self.assertEqual(apply_discount(19.98, 50), 9.99)

    def test_over_100_is_free_not_negative(self):
        self.assertEqual(apply_discount(80.0, 150), 0.0)

    def test_negative_is_no_discount(self):
        self.assertEqual(apply_discount(80.0, -20), 80.0)

    def test_bounds(self):
        self.assertEqual(apply_discount(80.0, 0), 80.0)
        self.assertEqual(apply_discount(80.0, 100), 0.0)
