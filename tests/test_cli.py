import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from openfct.batch import BatchStep
from openfct.cli import _archive_batch_steps, main
from openfct.registry import reset_registry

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

    def test_explicitly_disabled_case_is_config_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "cfg.json"
            cfg.write_text(
                '{"run":{"disabled_cases":["DEMO-001"]}}',
                encoding="utf-8",
            )
            with redirect_stdout(io.StringIO()) as out:
                code = main(
                    [
                        "--cases-dir",
                        str(EXAMPLES / "cases"),
                        "--config",
                        str(cfg),
                        "--case",
                        "DEMO-001",
                        "--plan",
                    ]
                )
        self.assertEqual(code, 2)
        self.assertIn("配置禁用", out.getvalue())

    def test_batch_reports_get_unique_run_directory(self):
        steps = [
            BatchStep("one", report_path=Path("reports/01.md")),
            BatchStep("two", report_path=Path("reports/02.md")),
        ]
        archived, report_dir = _archive_batch_steps(steps)
        self.assertIsNotNone(report_dir)
        self.assertEqual(
            archived[0].report_path.parent,
            archived[1].report_path.parent,
        )
        self.assertEqual(archived[0].report_path.name, "01.md")
        self.assertEqual(steps[0].report_path, Path("reports/01.md"))

    def test_cli_batch_writes_archived_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = root / "cases"
            cases.mkdir()
            (cases / "ok.py").write_text(
                "from openfct import BaseCase, register\n"
                "@register('OK-001')\n"
                "class C(BaseCase):\n"
                "    def run(self, ctx): ctx.check('ok', True)\n",
                encoding="utf-8",
            )
            cfg = root / "config.json"
            cfg.write_text("{}", encoding="utf-8")
            batch = root / "batch.json"
            batch.write_text(
                '{"steps":[{"label":"ok","cases":["OK-001"],'
                '"report":"reports/01.md","use_db":false}]}',
                encoding="utf-8",
            )
            with redirect_stdout(io.StringIO()) as out:
                code = main(
                    ["--batch", str(batch), "--no-pause"],
                    default_case_dirs=[cases],
                    default_config=cfg,
                    default_db=root / "results.db",
                    archive_batch_reports=True,
                )
            reports = list((root / "reports").glob("*/01.md"))
        self.assertEqual(code, 0)
        self.assertEqual(len(reports), 1)
        self.assertIn("报告目录", out.getvalue())

    def test_no_selection(self):
        with redirect_stdout(io.StringIO()):
            code = main(["--no-db"])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
