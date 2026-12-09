import tempfile
import unittest
from pathlib import Path

from openfct import CaseResult, Check, Status
from openfct.report import aggregate_status, render_markdown, render_text, save_markdown


def result(status):
    return CaseResult("DEMO-001", "示例", status, [Check("a", status is Status.PASS)])


class TestReport(unittest.TestCase):
    def test_aggregate(self):
        self.assertEqual(aggregate_status([]), Status.SKIP)
        self.assertEqual(aggregate_status([result(Status.PASS)]), Status.PASS)
        self.assertEqual(
            aggregate_status([result(Status.PASS), result(Status.FAIL)]), Status.FAIL
        )
        self.assertEqual(
            aggregate_status([result(Status.FAIL), result(Status.ERROR)]), Status.ERROR
        )
        self.assertEqual(aggregate_status([result(Status.SKIP)]), Status.SKIP)
        self.assertEqual(
            aggregate_status([result(Status.PASS), result(Status.SKIP)]),
            Status.SKIP,
        )

    def test_render(self):
        items = [result(Status.FAIL)]
        self.assertIn("DEMO-001", render_text(items))
        self.assertIn("FAIL", render_markdown(items))
        self.assertIn("| CASE ID |", render_markdown(items))

    def test_failed_checks_are_in_markdown(self):
        item = CaseResult(
            "HW-001",
            "硬件项",
            Status.FAIL,
            checks=[Check("电压", False, "实测 4.2V")],
        )
        text = render_markdown([item])
        self.assertIn("电压", text)
        self.assertIn("实测 4.2V", text)

    def test_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = save_markdown([result(Status.PASS)], Path(tmp) / "sub" / "r.md")
            self.assertIn("PASS", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
