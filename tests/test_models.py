import unittest

from hwtestkit.models import CaseResult, Check, SkipCase, Status


class TestModels(unittest.TestCase):
    def test_check_text(self):
        self.assertIn("OK", str(Check("x", True)))
        self.assertIn("NG", str(Check("x", False, "原因")))

    def test_case_result_counts_and_summary(self):
        result = CaseResult(
            case_id="DEMO-001",
            title="示例",
            status=Status.PASS,
            checks=[Check("a", True), Check("b", False)],
            duration=1.25,
        )
        self.assertEqual(result.passed, 1)
        self.assertIn("DEMO-001", result.summary())
        self.assertIn("1/2", result.summary())

    def test_skip_case_is_exception(self):
        with self.assertRaises(SkipCase):
            raise SkipCase("环境不具备")

    def test_status_values(self):
        self.assertEqual([s.value for s in Status], ["PASS", "FAIL", "ERROR", "SKIP"])


if __name__ == "__main__":
    unittest.main()
