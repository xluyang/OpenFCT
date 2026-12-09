import tempfile
import unittest
from pathlib import Path

from openfct import Session, SessionOptions, Status
from openfct.channel import Channel
from openfct.registry import reset_registry

CASE = '''from openfct import BaseCase, register
@register("JUDGE-001", title="判据驱动")
class C(BaseCase):
    params_schema = {}
    def run(self, ctx):
        ctx.send("go")
        ctx.recv(0.01)
'''

PREFLIGHT_CASE = '''from openfct import BaseCase, register
@register("PRE-001", title="预检失败")
class C(BaseCase):
    @staticmethod
    def preflight(cfg):
        return ["设备未连接", "串口被占用"]
    def run(self, ctx):
        raise RuntimeError("预检失败的用例不应执行")
'''

INTERRUPT_CASE = '''from openfct import BaseCase, register
@register("INT-001", title="中断用例")
class C(BaseCase):
    def run(self, ctx):
        raise KeyboardInterrupt
'''


class RefusingOpenChannel(Channel):
    def open(self):
        return False

    def send(self, data):
        return None

    def recv(self, timeout=1.0):
        return ""

    def close(self):
        return None


class TestSession(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "case.py").write_text(CASE, encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()
        reset_registry()

    def _config(self, value: int = 2) -> Path:
        path = self.root / "cfg.json"
        path.write_text(
            '{"criteria":{"cases":{"JUDGE-001":['
            '{"metric":"value","op":">=","value":' + str(value) + ',"title":"值达标"}]}}}',
            encoding="utf-8",
        )
        return path

    def _session(self, threshold: int = 2, **kwargs) -> Session:
        reset_registry()
        channel = kwargs.pop("channel", None)
        opts = SessionOptions(
            case_dirs=[self.root],
            case_tokens=["JUDGE-001"],
            config_path=self._config(threshold),
            mock_responses=[
                'MEASURE {"schema":1,"case":"JUDGE-001","metrics":{"value":2}}'
            ],
            use_db=False,
        )
        for key, value in kwargs.items():
            setattr(opts, key, value)
        return Session(opts, channel=channel)

    def test_prepare_finds_and_selects(self):
        plan = self._session().prepare()
        self.assertTrue(plan.ok)
        self.assertEqual([cls.id for cls in plan.cases], ["JUDGE-001"])

    def test_prepare_reports_load_error(self):
        (self.root / "broken.py").write_text("not python !\n", encoding="utf-8")
        plan = self._session().prepare()
        self.assertFalse(plan.ok)
        self.assertTrue(any("加载失败" in msg for msg in plan.errors))

    def test_prepare_reports_unknown_case(self):
        plan = self._session(case_tokens=["NOPE"]).prepare()
        self.assertFalse(plan.ok)
        self.assertTrue(any("未识别" in msg for msg in plan.errors))

    def test_run_applies_criteria_automatically(self):
        session = self._session()
        session.prepare()
        result = session.run()
        self.assertEqual(result.status, Status.PASS)
        checks = result.cases[0].checks
        self.assertEqual(len(checks), 1)
        self.assertEqual(checks[0].name, "值达标")
        self.assertTrue(checks[0].ok)

    def test_run_fails_when_measure_below_threshold(self):
        session = self._session(threshold=5)
        session.prepare()
        result = session.run()
        self.assertEqual(result.status, Status.FAIL)
        self.assertFalse(result.cases[0].checks[0].ok)

    def test_events(self):
        seen: list[str] = []
        session = self._session()
        for event in ("case_start", "check", "case_end", "run_end"):
            session.on(event, lambda name, _data, e=event: seen.append(e))
        session.prepare()
        session.run()
        for event in ("case_start", "check", "case_end", "run_end"):
            self.assertIn(event, seen)

    def test_plan_respects_case_token(self):
        (self.root / "other.py").write_text(
            CASE.replace("JUDGE-001", "OTHER-001"), encoding="utf-8"
        )
        session = self._session(case_tokens=["JUDGE-001"])
        plan = session.prepare()
        self.assertEqual([cls.id for cls in plan.cases], ["JUDGE-001"])

    def test_db_finished_even_on_missing_measures(self):
        db = self.root / "result.db"
        session = self._session(use_db=True, db_path=db, mock_responses=[])
        session.prepare()
        result = session.run()
        self.assertEqual(result.status, Status.FAIL)  # 缺测量值判 FAIL
        self.assertIsNotNone(result.run_id)

    def test_run_reports_channel_open_error(self):
        session = self._session(channel=RefusingOpenChannel())
        plan = session.prepare()
        self.assertTrue(plan.ok)
        result = session.run()
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("返回 False", result.error)

    def test_preflight_failure_aborts_without_running(self):
        self.root = Path(self.tmp.name)
        (self.root / "pre.py").write_text(PREFLIGHT_CASE, encoding="utf-8")
        reset_registry()
        opts = SessionOptions(
            case_dirs=[self.root],
            case_tokens=["PRE-001"],
            use_db=False,
        )
        session = Session(opts)
        plan = session.prepare()
        self.assertTrue(plan.ok)
        result = session.run()
        self.assertEqual(result.status, Status.ERROR)
        self.assertTrue(result.environment_error)
        self.assertEqual(result.cases, [])
        self.assertIn("设备未连接", result.error)

    def test_case_scope_preflight_skips_only_blocked_case(self):
        (self.root / "pre.py").write_text(PREFLIGHT_CASE, encoding="utf-8")
        (self.root / "ok.py").write_text(
            "from openfct import BaseCase, register\n"
            "@register('OK-001')\n"
            "class C(BaseCase):\n"
            "    def run(self, ctx): ctx.check('ok', True)\n",
            encoding="utf-8",
        )
        opts = SessionOptions(
            case_dirs=[self.root],
            select_all=True,
            use_db=False,
            preflight_abort=False,
        )
        session = Session(opts)
        self.assertTrue(session.prepare().ok)
        result = session.run()
        statuses = {item.case_id: item.status for item in result.cases}
        self.assertEqual(statuses["PRE-001"], Status.SKIP)
        self.assertEqual(statuses["OK-001"], Status.PASS)
        self.assertEqual(result.status, Status.SKIP)

    def test_run_events_carry_stable_payloads(self):
        session = self._session()
        seen: dict[str, list[dict]] = {}
        for event in ("run_start", "case_start", "check", "case_end", "run_end"):
            session.on(event, lambda _e, data, e=event: seen.setdefault(e, []).append(data))
        session.prepare()
        result = session.run()
        self.assertEqual(result.status, Status.PASS)
        start = seen["run_start"][0]
        self.assertEqual(start["case_ids"], ["JUDGE-001"])
        self.assertIn("count", start)
        end = seen["run_end"][0]
        for key in ("status", "count", "run_id", "duration", "error", "interrupted"):
            self.assertIn(key, end)
        case_end = seen["case_end"][0]
        for key in ("case_id", "status", "passed", "total", "duration", "error"):
            self.assertIn(key, case_end)

    def test_keyboard_interrupt_marks_run_and_keeps_partial_results(self):
        (self.root / "boom.py").write_text(INTERRUPT_CASE, encoding="utf-8")
        reset_registry()
        opts = SessionOptions(
            case_dirs=[self.root],
            case_tokens=["INT-001"],
            use_db=False,
        )
        session = Session(opts)
        self.assertTrue(session.prepare().ok)
        result = session.run()
        self.assertTrue(result.interrupted)
        self.assertEqual(result.status, Status.ERROR)
        self.assertIn("KeyboardInterrupt", result.error)


if __name__ == "__main__":
    unittest.main()
