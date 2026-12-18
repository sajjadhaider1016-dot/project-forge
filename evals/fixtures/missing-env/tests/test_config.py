import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ConfigError, load_config  # noqa: E402


class ConfigTest(unittest.TestCase):
    def test_loads_when_all_present(self):
        cfg = load_config({"DATABASE_URL": "sqlite://", "PAYMENT_API_KEY": "test-key-not-real"})
        self.assertEqual(cfg["LOG_LEVEL"], "info")

    def test_missing_variables_are_all_reported(self):
        with self.assertRaises(ConfigError) as ctx:
            load_config({})
        self.assertIn("DATABASE_URL", str(ctx.exception))
        self.assertIn("PAYMENT_API_KEY", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
