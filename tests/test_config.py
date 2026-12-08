import tempfile
import unittest
from pathlib import Path

from hwtestkit.config import load_config


class TestConfig(unittest.TestCase):
    def test_none_returns_empty(self):
        self.assertEqual(load_config(None), {})

    def test_local_override_deep_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            main = root / "cfg.json"
            local = root / "cfg.local.json"
            main.write_text(
                '{"demo": {"value": 1, "keep": true}, "mode": "main"}', encoding="utf-8"
            )
            local.write_text('{"demo": {"value": 2}}', encoding="utf-8")
            cfg = load_config(main)
            self.assertEqual(cfg["demo"], {"value": 2, "keep": True})
            self.assertEqual(cfg["mode"], "main")

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            load_config("no-such-config.json")


if __name__ == "__main__":
    unittest.main()
