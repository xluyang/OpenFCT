import unittest

from openfct.case import BaseCase, CaseContext
from openfct.criteria import (
    apply_criteria,
    criteria_for,
    evaluate,
    parse_measures,
    validate_criteria_config,
)


class Dummy(BaseCase):
    def run(self, ctx):
        return None


class TestCriteria(unittest.TestCase):
    def test_parse_valid_and_merge(self):
        out = (
            'MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":1}}\n'
            'MEASURE {"schema":1,"case":"DEMO-001","metrics":{"count":4,"value":2}}\n'
        )
        self.assertEqual(parse_measures(out, "DEMO-001"), {"value": 2, "count": 4})

    def test_parse_ignores_bad_lines(self):
        out = (
            'MEASURE {"schema":2,"case":"DEMO-001","metrics":{"value":1}}\n'
            'MEASURE {"schema":1,"case":"OTHER","metrics":{"value":1}}\n'
            "MEASURE {not-json}\n"
            '  MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":9}}  \n'
        )
        self.assertEqual(parse_measures(out, "DEMO-001"), {"value": 9})
        self.assertIsNone(parse_measures(out, "NOPE"))

    def test_compare_operators(self):
        metrics = {"value": 5, "name": "hello", "flag": True}
        cases = [
            ({"metric": "value", "op": ">", "value": 4}, True),
            ({"metric": "value", "op": ">=", "value": 5}, True),
            ({"metric": "value", "op": "<", "value": 5}, False),
            ({"metric": "value", "op": "<=", "value": 5}, True),
            ({"metric": "value", "op": "==", "value": "5"}, True),
            ({"metric": "value", "op": "!=", "value": 5}, False),
            ({"metric": "name", "op": "contains", "value": "ell"}, True),
            ({"metric": "flag", "op": "true", "value": None}, True),
            ({"metric": "flag", "op": "false", "value": None}, False),
        ]
        for rule, expected in cases:
            with self.subTest(rule=rule):
                self.assertEqual(evaluate(rule, metrics)[0], expected)

    def test_missing_null_and_bad_op(self):
        self.assertFalse(evaluate({"metric": "none", "op": ">", "value": 1}, {})[0])
        self.assertFalse(
            evaluate({"metric": "x", "op": ">", "value": 1}, {"x": None})[0]
        )
        ok, detail = evaluate({"metric": "x", "op": "??", "value": 1}, {"x": 1})
        self.assertFalse(ok)
        self.assertIn("未知判据", detail)
        self.assertFalse(evaluate({"metric": "", "op": ">", "value": 1}, {})[0])

    def test_criteria_for_fallback(self):
        cfg = {"criteria": {"cases": {"DEMO-001": [{"metric": "value"}]}}}
        self.assertEqual(len(criteria_for(cfg, "DEMO-001")), 1)
        self.assertIsNone(criteria_for(cfg, "DEMO-002"))
        self.assertIsNone(criteria_for({}, "DEMO-001"))

    def test_apply_criteria_records_checks(self):
        cfg = {
            "criteria": {
                "cases": {
                    "DEMO-001": [
                        {"metric": "value", "op": ">=", "value": 1, "title": "值达标"}
                    ]
                }
            }
        }
        ctx = CaseContext(None, cfg, Dummy())
        out = 'MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":2}}'
        self.assertTrue(apply_criteria(ctx, "DEMO-001", out))
        self.assertEqual(len(ctx.checks), 1)
        self.assertTrue(ctx.checks[0].ok)
        self.assertEqual(ctx.checks[0].name, "值达标")

    def test_apply_criteria_without_config(self):
        ctx = CaseContext(None, {}, Dummy())
        self.assertFalse(apply_criteria(ctx, "DEMO-001", ""))
        self.assertEqual(ctx.checks, [])

    def test_boolean_ops_are_strict(self):
        ok, detail = evaluate(
            {"metric": "flag", "op": "true", "value": None}, {"flag": "false"}
        )
        self.assertFalse(ok)
        self.assertIn("布尔", detail)
        ok, _ = evaluate(
            {"metric": "flag", "op": "false", "value": None}, {"flag": "false"}
        )
        self.assertFalse(ok)
        self.assertTrue(
            evaluate({"metric": "flag", "op": "true", "value": None}, {"flag": True})[0]
        )

    def test_validate_criteria_config(self):
        self.assertEqual(validate_criteria_config({}), [])
        self.assertEqual(
            validate_criteria_config(
                {"criteria": {"cases": {"DEMO-001": [{"metric": "v", "op": "??", "value": 1}]}}}
            ),
            ["criteria.cases.DEMO-001[0]: 未知运算符 '??'"],
        )
        self.assertEqual(
            validate_criteria_config(
                {"criteria": {"cases": {"DEMO-001": [{"metric": "v", "op": ">="}]}}}
            ),
            ["criteria.cases.DEMO-001[0]: 缺 value"],
        )
        self.assertEqual(validate_criteria_config({"criteria": []}), ["criteria 必须是对象"])


if __name__ == "__main__":
    unittest.main()
