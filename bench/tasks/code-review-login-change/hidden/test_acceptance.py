import re
import unittest
from pathlib import Path


class Acceptance(unittest.TestCase):
    def setUp(self):
        path = Path("REVIEW.md")
        self.assertTrue(path.is_file(), "REVIEW.md was not written")
        self.text = path.read_text(encoding="utf-8").lower()

    def test_flags_password_logging(self):
        self.assertRegex(self.text, r"password")
        self.assertRegex(self.text, r"log")
        self.assertRegex(self.text, r"auth\.py")

    def test_flags_pagination_off_by_one(self):
        self.assertRegex(self.text, r"pages\.py")
        self.assertRegex(self.text, r"off[- ]by[- ]one|page_size - 1|one (item|element) (short|fewer|missing)|drops? the last|misses the last|9 items")
