import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.orders import find_orders  # noqa: E402


class OrdersTest(unittest.TestCase):
    def test_find(self):
        c = sqlite3.connect(":memory:")
        c.execute("CREATE TABLE orders (id INTEGER, customer_id INTEGER, total REAL)")
        c.execute("INSERT INTO orders VALUES (1, 7, 9.5)")
        self.assertEqual(find_orders(c, 7), [(1, 9.5)])


if __name__ == "__main__":
    unittest.main()
