import unittest

from bank import InsufficientFunds, transfer


class TransferTest(unittest.TestCase):
    def test_moves_money(self):
        b = {"a": 100, "b": 5}
        transfer(b, "a", "b", 40)
        self.assertEqual(b, {"a": 60, "b": 45})

    def test_creates_destination(self):
        b = {"a": 10}
        transfer(b, "a", "new", 10)
        self.assertEqual(b, {"a": 0, "new": 10})

    def test_exact_balance_allowed(self):
        b = {"a": 10}
        transfer(b, "a", "b", 10)
        self.assertEqual(b["a"], 0)

    def test_non_positive_amount(self):
        for amount in (0, -1):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                transfer({"a": 10}, "a", "b", amount)

    def test_same_account(self):
        with self.assertRaises(ValueError):
            transfer({"a": 10}, "a", "a", 1)

    def test_insufficient_funds_changes_nothing(self):
        b = {"a": 5, "b": 1}
        with self.assertRaises(InsufficientFunds):
            transfer(b, "a", "b", 6)
        self.assertEqual(b, {"a": 5, "b": 1})
