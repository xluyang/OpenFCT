import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from hwtestkit.cli import main
from hwtestkit.registry import reset_registry

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class TestCli(unittest.TestCase):
    def setUp(self):
        reset_registry()

    def test_selftest(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main(["--selftest"])
        self.assertEqual(code, 0)
        self.assertIn("13/13", out.getvalue())

    def test_list_and_plan(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main(["--cases-dir", str(EXAMPLES / "cases"), "--list"])
        self.assertEqual(code, 0)
        self.assertIn("DEMO-001", out.getvalue())

        with redirect_stdout(io.StringIO()):
            code = main(
                [
                    "--cases-dir",
                    str(EXAMPLES / "cases"),
                    "--config",
                    str(EXAMPLES / "config.json"),
                    "--plan",
                ]
            )
        self.assertEqual(code, 0)

    def test_run_offline_demo(self):
        with redirect_stdout(io.StringIO()) as out:
            code = main(
                [
                    "--cases-dir",
                    str(EXAMPLES / "cases"),
                    "--case",
                    "DEMO-001",
                    "--config",
                    str(EXAMPLES / "config.json"),
                    "--no-db",
                ]
            )
        self.assertEqual(code, 0)
        self.assertIn("PASS", out.getvalue())

    def test_plan_reports_config_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg.json"
            cfg.write_text(
                '{"cases": {"DEMO-001": {"params": {"value": "oops"}}}}',
                encoding="utf-8",
            )
            base = ["--cases-dir", str(EXAMPLES / "cases"), "--config", str(cfg)]
            with redirect_stdout(io.StringIO()) as out:
                code = main(base + ["--plan"])
            self.assertEqual(code, 2)  # 准备失败 = 2，不再与测试失败共用
            self.assertIn("配置错误", out.getvalue())
            with redirect_stdout(io.StringIO()):
                code = main(base + ["--case", "DEMO-001", "--no-db"])
            self.assertEqual(code, 2)

    def test_unknown_token(self):
        with redirect_stdout(io.StringIO()):
            code = main(
                ["--cases-dir", str(EXAMPLES / "cases"), "--case", "NOPE", "--no-db"]
            )
        self.assertEqual(code, 2)

    def test_no_selection(self):
        with redirect_stdout(io.StringIO()):
            code = main(["--no-db"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
