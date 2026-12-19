import unittest

from duration import parse_duration


class Existing(unittest.TestCase):
    def test_existing_forms(self):
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("45m"), 2700)
        self.assertEqual(parse_duration("2h"), 7200)

    def test_bare_number_is_still_minutes(self):
        self.assertEqual(parse_duration("90"), 5400)
        self.assertEqual(parse_duration(" 5 "), 300)

    def test_case_and_whitespace(self):
        self.assertEqual(parse_duration("  1H30M "), 5400)

    def test_invalid_still_rejected(self):
        for bad in ["", "h", "1x", "m30", "1h 30m", "-5", "1.5h"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_duration(bad)


class Seconds(unittest.TestCase):
    def test_seconds(self):
        self.assertEqual(parse_duration("45s"), 45)
        self.assertEqual(parse_duration("1m30s"), 90)
        self.assertEqual(parse_duration("2h5m10s"), 7510)
        self.assertEqual(parse_duration("10S"), 10)
