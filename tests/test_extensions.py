"""扩展点回归：自定义 Context 工厂 + 配置驱动的用例过滤。"""

import json
import tempfile
import unittest
from pathlib import Path

from openfct import (
    BaseCase,
    BatchStep,
    CaseContext,
    Runner,
    Session,
    SessionOptions,
    Status,
    plan_batch,
    run_batch,
)
from openfct.config import case_filter_rules
from openfct.registry import Registry, reset_registry


class MarkerContext(CaseContext):
    """项目自定义上下文：多带一个标记，用例据此判定工厂是否真的生效。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.marker = "custom"


class MarkerCase(BaseCase):
    def run(self, ctx):
        ctx.check("自定义上下文生效", getattr(ctx, "marker", "") == "custom")


def _case_file(case_id, tag):
    return (
        "from openfct import BaseCase, register\n"
        f'@register("{case_id}", title="{case_id}", tags=("{tag}",))\n'
        "class C(BaseCase):\n"
        "    def run(self, ctx):\n"
        '        ctx.check("ok", True)\n'
    )


class TestContextFactory(unittest.TestCase):
    def test_runner_uses_factory(self):
        result = Runner(context_factory=MarkerContext).run_one(MarkerCase)
        self.assertEqual(result.status, Status.PASS)
        self.assertTrue(result.checks[0].ok)

    def test_runner_default_is_unchanged(self):
        result = Runner().run_one(MarkerCase)
        self.assertEqual(result.status, Status.FAIL)

    def test_session_passes_factory_to_runner(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "ctx_case.py").write_text(
                "from openfct import BaseCase, register\n"
                '@register("CTX-001", title="上下文")\n'
                "class C(BaseCase):\n"
                "    def run(self, ctx):\n"
                '        ctx.check("工厂生效", getattr(ctx, "marker", "") == "custom")\n',
                encoding="utf-8",
            )
            reset_registry()
            opts = SessionOptions(
                case_dirs=[root],
                case_tokens=["CTX-001"],
                use_db=False,
                context_factory=MarkerContext,
            )
            result = Session(opts).run()
            self.assertEqual(result.status, Status.PASS)
            self.assertTrue(result.cases[0].checks[0].ok)
        reset_registry()


class TestCaseFiltering(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        for name, case_id, tag in (
            ("bt.py", "BT-001", "bt"),
            ("spi.py", "SPI-001", "spi"),
            ("wifi.py", "WIFI-001", "wifi"),
        ):
            (self.root / name).write_text(_case_file(case_id, tag), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()
        reset_registry()

    def _plan(self, run_section):
        cfg = self.root / "cfg.json"
        cfg.write_text(json.dumps({"run": run_section}), encoding="utf-8")
        reset_registry()
        opts = SessionOptions(
            case_dirs=[self.root],
            select_all=True,
            config_path=cfg,
            use_db=False,
        )
        return Session(opts).prepare()

    def test_no_rules_is_noop(self):
        plan = self._plan({})
        self.assertEqual([cls.id for cls in plan.cases], ["BT-001", "SPI-001", "WIFI-001"])
        self.assertEqual(plan.skipped, [])
        self.assertTrue(plan.ok)

    def test_disabled_by_tag(self):
        plan = self._plan({"disabled_cases": ["bt", "wifi"]})
        self.assertEqual([cls.id for cls in plan.cases], ["SPI-001"])
        self.assertEqual(set(plan.skipped), {"BT-001", "WIFI-001"})
        self.assertTrue(plan.ok)

    def test_enabled_then_disabled(self):
        plan = self._plan({"enabled_cases": ["spi", "wifi"], "disabled_cases": ["wifi"]})
        self.assertEqual([cls.id for cls in plan.cases], ["SPI-001"])
        self.assertEqual(set(plan.skipped), {"BT-001", "WIFI-001"})

    def test_all_filtered_is_reported_as_skipped(self):
        plan = self._plan({"disabled_cases": ["bt", "spi", "wifi"]})
        self.assertTrue(plan.ok)
        self.assertEqual(plan.cases, [])
        self.assertEqual(set(plan.skipped), {"BT-001", "SPI-001", "WIFI-001"})

    def test_unknown_filter_rule_is_plan_error(self):
        plan = self._plan({"disabled_cases": ["not-a-case"]})
        self.assertFalse(plan.ok)
        self.assertTrue(any("not-a-case" in error for error in plan.errors))


class TestBatchFiltering(unittest.TestCase):
    def test_filter_rules_are_parsed(self):
        cfg = {"run": {"disabled_cases": ["wifi"], "enabled_cases": ["spi", "wifi"]}}
        allow, deny = case_filter_rules(cfg)
        self.assertEqual(allow, ["spi", "wifi"])
        self.assertEqual(deny, ["wifi"])

    def test_run_batch_marks_fully_filtered_step_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "spi.py").write_text(_case_file("SPI-001", "spi"), encoding="utf-8")
            (root / "wifi.py").write_text(
                _case_file("WIFI-001", "wifi"),
                encoding="utf-8",
            )
            cfg = root / "cfg.json"
            cfg.write_text(
                json.dumps({"run": {"disabled_cases": ["wifi"]}}), encoding="utf-8"
            )
            steps = [
                BatchStep(label="WiFi", case_dirs=[root], case_tokens=["wifi"], use_db=False),
                BatchStep(label="SPI", case_dirs=[root], case_tokens=["spi"], use_db=False),
            ]
            reset_registry()
            previews = plan_batch(
                steps,
                registry=Registry(),
                config_path=cfg,
            )
            self.assertEqual(previews[0][1].skipped, ["WIFI-001"])
            outcome = run_batch(
                steps,
                registry=Registry(),
                config_path=cfg,
                print_progress=False,
            )
            self.assertEqual(
                [item.step.label for item in outcome.steps],
                ["WiFi", "SPI"],
            )
            self.assertTrue(outcome.steps[0].excluded)
            self.assertFalse(outcome.steps[1].excluded)
            self.assertEqual(outcome.status, Status.PASS)
        reset_registry()


if __name__ == "__main__":
    unittest.main()
