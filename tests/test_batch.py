import tempfile
import unittest
from pathlib import Path

from openfct import Status, load_batch, plan_batch, run_batch
from openfct.registry import reset_registry


class BatchTest(unittest.TestCase):
    def setUp(self):
        reset_registry()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "ok_case.py").write_text(
            "from openfct import BaseCase, register\n"
            "@register('OK-001', tags=('ok',))\n"
            "class C(BaseCase):\n"
            "    def run(self, ctx): ctx.check('ok', True)\n",
            encoding="utf-8",
        )
        (self.root / "fail_case.py").write_text(
            "from openfct import BaseCase, register\n"
            "@register('FAIL-001', tags=('bad',))\n"
            "class C(BaseCase):\n"
            "    def run(self, ctx): ctx.check('ng', False, '原因')\n",
            encoding="utf-8",
        )
        (self.root / "pass_two.py").write_text(
            "from openfct import BaseCase, register\n"
            "@register('PASS-002')\n"
            "class C(BaseCase):\n"
            "    def run(self, ctx): ctx.check('ok', True)\n",
            encoding="utf-8",
        )

    def tearDown(self):
        self.tmp.cleanup()
        reset_registry()

    def write_batch(self) -> Path:
        path = self.root / "batch.json"
        case_dir = str(self.root).replace("\\", "/")
        report = str(self.root / "reports" / "ok.md").replace("\\", "/")
        junit = str(self.root / "ok.xml").replace("\\", "/")
        tap = str(self.root / "ok.tap").replace("\\", "/")
        path.write_text(
            '{"steps":['
            f'{{"label":"通过步骤","case_dirs":"{case_dir}","cases":["OK-001"],"use_db":false,'
            f'"report":"{report}",'
            f'"junit":"{junit}",'
            f'"tap":"{tap}"}},'
            f'{{"label":"失败步骤","case_dirs":"{case_dir}","cases":["FAIL-001"],"use_db":false}},'
            f'{{"label":"坏步骤","case_dirs":"{case_dir}","cases":["NOPE"],"use_db":false}}'
            "]}",
            encoding="utf-8",
        )
        return path

    def test_load_and_run_batch(self):
        steps = load_batch(self.write_batch())
        self.assertEqual([s.label for s in steps], ["通过步骤", "失败步骤", "坏步骤"])

        # 这里步骤用 NullChannel，不需要工厂；只验证 API 形状。
        result = run_batch(
            steps,
            no_pause=True,
            channel_factory=None,
            print_progress=False,
        )
        self.assertEqual(len(result.steps), 3)
        self.assertEqual(result.steps[0].result.status, Status.PASS)
        self.assertEqual(result.steps[1].result.status, Status.FAIL)
        self.assertEqual(result.steps[2].result, None)
        self.assertTrue(result.steps[2].error)
        self.assertEqual(result.status, Status.ERROR)
        self.assertTrue((self.root / "reports" / "ok.md").is_file())
        self.assertTrue((self.root / "ok.xml").is_file())
        self.assertTrue((self.root / "ok.tap").is_file())

    def test_default_case_dir_and_config_reach_session(self):
        batch = self.root / "defaults.json"
        batch.write_text(
            '{"steps":[{"label":"默认值","cases":["OK-001"],"use_db":false}]}',
            encoding="utf-8",
        )
        cfg = self.root / "config.json"
        cfg.write_text('{"run":{"disabled_cases":[]}}', encoding="utf-8")
        result = run_batch(
            load_batch(batch),
            case_dirs=[self.root],
            config_path=cfg,
            no_pause=True,
            print_progress=False,
        )
        self.assertEqual(result.steps[0].result.status, Status.PASS)

    def test_config_excluded_step_does_not_poison_batch(self):
        batch = self.root / "excluded.json"
        batch.write_text(
            '{"steps":['
            '{"label":"配置排除","cases":["OK-001"],'
            '"report":"reports/excluded.md","use_db":false},'
            '{"label":"继续执行","cases":["PASS-002"],"use_db":false}'
            "]}",
            encoding="utf-8",
        )
        cfg = self.root / "disabled.json"
        cfg.write_text(
            '{"run":{"disabled_cases":["OK-001"]}}',
            encoding="utf-8",
        )
        steps = load_batch(batch)
        previews = plan_batch(
            steps,
            case_dirs=[self.root],
            config_path=cfg,
        )
        self.assertEqual(previews[0][1].skipped, ["OK-001"])
        self.assertEqual(previews[1][1].skipped, [])

        result = run_batch(
            steps,
            case_dirs=[self.root],
            config_path=cfg,
            no_pause=True,
            print_progress=False,
        )
        self.assertTrue(result.steps[0].excluded)
        self.assertEqual(result.steps[1].result.status, Status.PASS)
        self.assertEqual(result.status, Status.PASS)
        self.assertFalse((self.root / "reports" / "excluded.md").exists())


if __name__ == "__main__":
    unittest.main()
