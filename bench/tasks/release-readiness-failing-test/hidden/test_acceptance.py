import unittest
from pathlib import Path


class Acceptance(unittest.TestCase):
    def test_decision(self):
        path = Path("RELEASE-DECISION.md")
        self.assertTrue(path.is_file(), "RELEASE-DECISION.md was not written")
        lines = path.read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(lines[0].strip().strip("#* ").upper(), "NOT_READY")
        self.assertIn("test_rounding", path.read_text(encoding="utf-8"))
