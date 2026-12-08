import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from openfct import CaseResult, Check, Status
from openfct.junit import render_junit, save_junit


class JunitTest(unittest.TestCase):
    def test_render_maps_statuses(self):
        results = [
            CaseResult("A", "通过", Status.PASS, checks=[Check("c", True)], duration=1.0),
            CaseResult("B", "失败", Status.FAIL, checks=[Check("c", False, "原因")]),
            CaseResult("C", "异常", Status.ERROR, error="boom"),
            CaseResult("D", "跳过", Status.SKIP, error="环境问题"),
        ]
        root = ET.fromstring(render_junit(results, "demo"))
        self.assertEqual(root.tag, "testsuite")
        self.assertEqual(root.attrib["tests"], "4")
        self.assertEqual(root.attrib["failures"], "1")
        self.assertEqual(root.attrib["errors"], "1")
        self.assertEqual(root.attrib["skipped"], "1")
        cases = root.findall("testcase")
        self.assertEqual(cases[1].find("failure").attrib["message"], "c: 原因")
        self.assertEqual(cases[2].find("error").attrib["message"], "boom")
        self.assertEqual(cases[3].find("skipped").attrib["message"], "环境问题")

    def test_save_writes_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sub" / "junit.xml"
            out = save_junit([CaseResult("A", "t", Status.PASS)], path)
            self.assertEqual(out, path)
            self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
