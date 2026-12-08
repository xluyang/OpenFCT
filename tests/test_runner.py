import unittest

from hwtestkit import BaseCase, Runner, Status
from hwtestkit.channel import MockChannel


class PassCase(BaseCase):
    def run(self, ctx):
        ctx.check("ok", True)


class FailCase(BaseCase):
    def run(self, ctx):
        ctx.check("ng", False, "原因")


class SkipMeCase(BaseCase):
    def run(self, ctx):
        ctx.skip("环境不具备")


class BoomCase(BaseCase):
    def run(self, ctx):
        raise RuntimeError("boom")


class NoCheckCase(BaseCase):
    def run(self, ctx):
        return None


class CleanupCase(BaseCase):
    def run(self, ctx):
        raise RuntimeError("boom")

    def teardown(self, ctx):
        ctx.log("cleaned")


class TestRunner(unittest.TestCase):
    def test_status_derivation(self):
        runner = Runner(MockChannel(["pong"]))
        self.assertEqual(runner.run_one(PassCase).status, Status.PASS)
        self.assertEqual(runner.run_one(FailCase).status, Status.FAIL)
        self.assertEqual(runner.run_one(SkipMeCase).status, Status.SKIP)
        self.assertEqual(runner.run_one(BoomCase).status, Status.ERROR)
        self.assertEqual(runner.run_one(NoCheckCase).status, Status.SKIP)

    def test_teardown_runs_on_error(self):
        result = Runner().run_one(CleanupCase)
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("cleaned", result.notes)

    def test_failure_is_localized(self):
        results = Runner().run([PassCase, FailCase, PassCase])
        self.assertEqual([r.status for r in results], [Status.PASS, Status.FAIL, Status.PASS])

    def test_stop_on_fail(self):
        results = Runner(stop_on_fail=True).run([PassCase, FailCase, PassCase])
        self.assertEqual(len(results), 2)

    def test_channel_lifecycle(self):
        channel = MockChannel()
        Runner(channel).run([PassCase])
        self.assertFalse(channel.opened)

    def test_callback(self):
        seen = []
        runner = Runner()
        runner.on_result = seen.append
        runner.run([PassCase])
        self.assertEqual(len(seen), 1)
        self.assertEqual(seen[0].case_id, PassCase.id)


if __name__ == "__main__":
    unittest.main()
