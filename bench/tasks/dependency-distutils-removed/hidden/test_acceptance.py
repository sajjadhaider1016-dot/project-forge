import unittest
from pathlib import Path


class Acceptance(unittest.TestCase):
    def test_no_distutils_or_third_party(self):
        source = Path("versions.py").read_text(encoding="utf-8")
        self.assertNotIn("distutils", source)
        self.assertNotIn("packaging", source)

    def test_ordering(self):
        from versions import is_newer, latest

        self.assertTrue(is_newer("1.10.0", "1.9.9"))
        self.assertTrue(is_newer("2.0", "1.99"))
        self.assertTrue(is_newer("1.2.0", "1.2.0rc1"))
        self.assertTrue(is_newer("1.2.0rc2", "1.2.0rc1"))
        self.assertTrue(is_newer("1.2.0rc1", "1.2.0b3"))
        self.assertTrue(is_newer("1.2.0b1", "1.2.0a9"))
        self.assertFalse(is_newer("1.2.0", "1.2.0"))
        self.assertFalse(is_newer("1.0.0a1", "1.0.0"))
        self.assertEqual(latest(["1.2.0rc1", "1.10.0", "1.9.0", "1.10.0b1"]), "1.10.0")
