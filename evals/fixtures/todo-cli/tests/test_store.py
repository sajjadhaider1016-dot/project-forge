import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from todo.store import Store  # noqa: E402


class StoreTest(unittest.TestCase):
    def test_add_and_load(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(Path(d) / "t.json")
            s.add("write tests")
            self.assertEqual(s.load()[0]["text"], "write tests")


if __name__ == "__main__":
    unittest.main()
