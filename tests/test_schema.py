import unittest

from hwtestkit import BaseCase, Param, Runner, Status, resolve_params, validate_case_config
from hwtestkit.schema import section_path


class Sample(BaseCase):
    id = "SAMPLE-001"
    title = "参数样例"
    params_schema = {
        "value": Param(int, minimum=1, description="采样值"),
        "mode": Param(str, choices=("fast", "slow"), default="fast", required=False),
        "label": str,
    }

    def run(self, ctx):
        ctx.check("ok", True)


class Legacy(BaseCase):
    id = "LEGACY-001"
    config_section = "legacy.section"
    params_schema = {"value": int}

    def run(self, ctx):
        ctx.check("ok", True)


def make_cfg(section: str, values: dict) -> dict:
    node: object = values
    for part in reversed(section.split(".")):
        node = {part: node}
    return node  # type: ignore[return-value]


class TestSchema(unittest.TestCase):
    def test_default_section_path(self):
        self.assertEqual(section_path(Sample), "cases.SAMPLE-001.params")
        self.assertEqual(section_path(Legacy), "legacy.section")

    def test_valid_config(self):
        cfg = make_cfg("cases.SAMPLE-001.params", {"value": 5, "label": "x"})
        self.assertEqual(validate_case_config(cfg, Sample), [])

    def test_missing_required_and_section(self):
        errors = validate_case_config(
            make_cfg("cases.SAMPLE-001.params", {"label": "x"}), Sample
        )
        self.assertTrue(any("value: 必填参数缺失" in e for e in errors))
        errors = validate_case_config({}, Sample)
        self.assertTrue(any("缺配置段" in e for e in errors))

    def test_bool_is_not_int(self):
        cfg = make_cfg("cases.SAMPLE-001.params", {"value": True, "label": "x"})
        errors = validate_case_config(cfg, Sample)
        self.assertTrue(any("期望 int，实际 bool" in e for e in errors))

    def test_choices_and_range(self):
        base = {"value": 5, "label": "x"}
        errors = validate_case_config(
            make_cfg("cases.SAMPLE-001.params", {**base, "mode": "bad"}), Sample
        )
        self.assertTrue(any("不在" in e for e in errors))
        errors = validate_case_config(
            make_cfg("cases.SAMPLE-001.params", {"value": 0, "label": "x"}), Sample
        )
        self.assertTrue(any("小于下限" in e for e in errors))

    def test_unknown_key_but_note_allowed(self):
        cfg = make_cfg(
            "cases.SAMPLE-001.params",
            {"value": 1, "label": "x", "_note": "说明", "typo": 2},
        )
        errors = validate_case_config(cfg, Sample)
        self.assertEqual(len(errors), 1)
        self.assertIn("typo", errors[0])

    def test_defaults_resolved(self):
        cfg = make_cfg("cases.SAMPLE-001.params", {"value": 7, "label": "x"})
        params = resolve_params(cfg, Sample)
        self.assertEqual(params["value"], 7)
        self.assertEqual(params["mode"], "fast")

    def test_custom_section(self):
        self.assertEqual(validate_case_config(make_cfg("legacy.section", {"value": 3}), Legacy), [])
        self.assertTrue(validate_case_config({}, Legacy))

    def test_invalid_schema_declared(self):
        class Broken(BaseCase):
            id = "BROKEN-001"
            params_schema = ["value"]

            def run(self, ctx):
                return None

        self.assertTrue(validate_case_config({}, Broken))

    def test_runner_rejects_invalid_config(self):
        result = Runner(cfg={}).run([Sample])[0]
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("配置校验失败", result.error)

    def test_runner_validation_can_be_disabled(self):
        result = Runner(cfg={}, validate_config=False).run([Sample])[0]
        self.assertEqual(result.status, Status.PASS)


if __name__ == "__main__":
    unittest.main()
