import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from userapi.app import handle  # noqa: E402


class ApiTest(unittest.TestCase):
    def test_health(self):
        self.assertEqual(handle("GET", "/health")[0], 200)

    def test_existing_user(self):
        status, body = handle("GET", "/users/1")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["name"], "Ada")

    def test_missing_user_returns_404(self):
        status, body = handle("GET", "/users/999")
        self.assertEqual(status, 404)
        self.assertIn("error", json.loads(body))


if __name__ == "__main__":
    unittest.main()
