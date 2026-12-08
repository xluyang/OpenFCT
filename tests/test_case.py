import unittest

from hwtestkit import BaseCase
from hwtestkit.case import CaseContext
from hwtestkit.channel import MockChannel
from hwtestkit.models import SkipCase


class Demo(BaseCase):
    def run(self, ctx):
        return None


class TestCaseContext(unittest.TestCase):
    def setUp(self):
        self.ctx = CaseContext(MockChannel(["pong"]), {"demo": {"value": 1}}, Demo())

    def test_check_helpers(self):
        self.assertTrue(self.ctx.check("ok", True))
        self.assertFalse(self.ctx.check("ng", False, "原因"))
        self.assertTrue(self.ctx.check_eq("eq", 1, 1))
        self.assertTrue(self.ctx.check_in("in", 2, [1, 2]))
        self.assertTrue(self.ctx.check_contains("contains", "abcdef", "cd"))
        self.assertEqual(len(self.ctx.checks), 5)

    def test_skip_raises(self):
        with self.assertRaises(SkipCase):
            self.ctx.skip("环境不具备")

    def test_notes_and_data(self):
        self.ctx.log("一条日志")
        self.ctx.save("key", 42)
        self.assertEqual(self.ctx.notes, ["一条日志"])
        self.assertEqual(self.ctx.load("key"), 42)
        self.assertIsNone(self.ctx.load("missing"))

    def test_send_recv_transcript(self):
        self.ctx.send("ping")
        out = self.ctx.recv(0.01)
        self.assertEqual(out, "pong")
        self.assertEqual(self.ctx.transcript, [("SEND", "ping"), ("RECV", "pong")])


if __name__ == "__main__":
    unittest.main()
