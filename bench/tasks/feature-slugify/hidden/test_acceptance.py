import unittest

from textutil import slugify, title_case


class Acceptance(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")

    def test_accents(self):
        self.assertEqual(slugify("Crème Brûlée à la carte"), "creme-brulee-a-la-carte")

    def test_runs_and_edges(self):
        self.assertEqual(slugify("  --Multiple   spaces__and***symbols--  "), "multiple-spaces-and-symbols")

    def test_non_latin_dropped(self):
        self.assertEqual(slugify("日本 Tokyo 2026"), "tokyo-2026")

    def test_empty(self):
        self.assertEqual(slugify("!!!"), "")
        self.assertEqual(slugify(""), "")

    def test_truncate_without_trailing_hyphen(self):
        self.assertEqual(slugify("abc def ghi", max_length=4), "abc")
        self.assertEqual(slugify("abcdef", max_length=3), "abc")
        self.assertLessEqual(len(slugify("word " * 40)), 50)
        self.assertFalse(slugify("word " * 40).endswith("-"))

    def test_title_case_unchanged(self):
        self.assertEqual(title_case("hello big world"), "Hello Big World")
