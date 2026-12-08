import tempfile
import unittest
from pathlib import Path

from openfct import CaseResult, Check, Status
from openfct.tap import render_tap, save_tap


class TapTest(unittest.TestCase):
    def test_render_tap_lines(self):
        results = [
            CaseResult("A", "通过", Status.PASS, checks=[Check("c", True)]),
            CaseResult("B", "失败", Status.FAIL, checks=[Check("c", False, "原因")]),
            CaseResult("C", "跳过", Status.SKIP, error="环境问题"),
        ]
        text = render_tap(results)
        self.assertTrue(text.startswith("TAP version 13\n1..3\n"))
        self.assertIn("ok 1 - A - 通过", text)
        self.assertIn("not ok 2 - B - 失败 # FAIL c: 原因", text)
        self.assertIn("ok 3 - C - 跳过 # SKIP 环境问题", text)

    def test_save_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.tap"
            self.assertEqual(save_tap([], path), path)
            self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
