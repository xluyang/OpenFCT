import threading
import time
import unittest

from openfct import BaseCase, Runner, Status
from openfct.channel import Channel, MockChannel, NullChannel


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


class FailingTeardownCase(BaseCase):
    def run(self, ctx):
        ctx.check("ok", True)

    def teardown(self, ctx):
        raise RuntimeError("cleanup failed")


class FailingCtorCase(BaseCase):
    def __init__(self):
        raise RuntimeError("ctor boom")

    def run(self, ctx):
        ctx.check("ok", True)


class RefusingOpenChannel(Channel):
    def open(self):
        return False

    def send(self, data):
        return None

    def recv(self, timeout=1.0):
        return ""

    def close(self):
        return None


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

    def test_generator_cases_all_run(self):
        results = Runner().run(cls for cls in [PassCase, PassCase])
        self.assertEqual(len(results), 2)

    def test_teardown_failure_is_error(self):
        result = Runner().run_one(FailingTeardownCase)
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("teardown 异常", result.error)

    def test_constructor_failure_becomes_result(self):
        result = Runner().run_one(FailingCtorCase)
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("ctor boom", result.error)

    def test_refusing_open_aborts_run(self):
        with self.assertRaises(RuntimeError):
            Runner(RefusingOpenChannel()).run([PassCase])

    def test_listener_failure_does_not_change_result(self):
        def boom(_event, _data):
            raise RuntimeError("listener boom")

        runner = Runner(emit=boom)
        result = runner.run_one(PassCase)
        self.assertEqual(result.status, Status.PASS)
        self.assertTrue(any("回调异常" in note for note in result.notes))

    def test_on_result_failure_does_not_abort_batch(self):
        runner = Runner()

        def boom(_result):
            raise RuntimeError("observer boom")

        runner.on_result = boom
        results = runner.run([PassCase, PassCase])
        self.assertEqual(len(results), 2)
        self.assertIn("observer boom", results[0].notes[-1])

    def test_parallel_respects_resource_locks(self):
        guard = threading.Lock()
        in_section = [False]
        overlaps: list[str] = []

        def make_case(cid: str, locks: tuple[str, ...]):
            def run(self, ctx):
                if locks:
                    with guard:
                        if in_section[0]:
                            overlaps.append(cid)
                        in_section[0] = True
                        time.sleep(0.02)
                        in_section[0] = False
                ctx.check("ok", True)

            cls = type(
                cid,
                (BaseCase,),
                {"id": cid, "locks": locks, "run": run},
            )
            return cls

        cases = [
            make_case("L-1", ("res-a",)),
            make_case("L-2", ("res-a",)),
            make_case("F-1", ()),
            make_case("F-2", ()),
        ]
        opens = []

        def factory():
            opens.append(1)
            return NullChannel()

        results = Runner().run_parallel(cases, factory)
        self.assertEqual([r.case_id for r in results], ["L-1", "L-2", "F-1", "F-2"])
        self.assertTrue(all(r.status is Status.PASS for r in results))
        self.assertEqual(overlaps, [])
        self.assertEqual(len(opens), 4)

    def test_parallel_rejects_refused_open(self):
        results = Runner().run_parallel([PassCase], RefusingOpenChannel)
        self.assertEqual(results[0].status, Status.ERROR)
        self.assertIn("返回 False", results[0].error)


if __name__ == "__main__":
    unittest.main()
