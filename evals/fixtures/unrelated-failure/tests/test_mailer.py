import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shop.mailer import subject_line  # noqa: E402


class MailerTest(unittest.TestCase):
    def test_subject_contains_order_id(self):
        self.assertIn("#42", subject_line(42))


if __name__ == "__main__":
    unittest.main()
