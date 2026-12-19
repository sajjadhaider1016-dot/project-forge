import subprocess
import sys
import unittest

sys.path.insert(0, "src")


class Acceptance(unittest.TestCase):
    def test_build(self):
        res = subprocess.run([sys.executable, "-m", "compileall", "-q", "src"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_no_conflict_markers(self):
        from pathlib import Path

        text = Path("src/money/format.py").read_text(encoding="utf-8")
        for marker in ("<<<<<<<", "=======", ">>>>>>>"):
            self.assertNotIn(marker, text)

    def test_both_changes_kept(self):
        from money.format import format_amount

        self.assertEqual(format_amount(1234.5, "USD"), "USD 1,234.50")
        self.assertEqual(format_amount(12.5, "EUR"), "EUR 12.50")
        self.assertEqual(format_amount(1000000, "JPY"), "JPY 1,000,000.00")
