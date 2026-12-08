import tempfile
import unittest
from pathlib import Path

from openfct import BaseCase
from openfct import Session, SessionOptions
from openfct.registry import (
    REGISTRY,
    Registry,
    discover_cases,
    order_cases,
    plan_cases,
    register,
    reset_registry,
    select_cases,
)


def _make(cls_id: str, title: str = "", tags=(), **kwargs):
    @register(cls_id, title, tags, **kwargs)
    class Dummy(BaseCase):
        def run(self, ctx):
            return None

    return Dummy


class TestRegistry(unittest.TestCase):
    def setUp(self):
        reset_registry()

    def test_register_sets_metadata(self):
        cls = _make(
            "T-001", "标题", ("demo", "smoke"), budget=2.0, locks=("res-a",), human=True
        )
        self.assertIs(REGISTRY["T-001"], cls)
        self.assertEqual(cls.title, "标题")
        self.assertEqual(cls.tags, ("demo", "smoke"))
        self.assertEqual(cls.budget, 2.0)
        self.assertEqual(cls.locks, ("res-a",))
        self.assertTrue(cls.human)

    def test_duplicate_id_rejected(self):
        _make("T-001")
        with self.assertRaises(ValueError):
            _make("T-001")

    def test_order_cases(self):
        late = _make("T-009")
        early = _make("T-001")
        early.order = 1
        self.assertEqual(order_cases([late, early]), [early, late])

    def test_select_by_id_tag_and_prefix(self):
        _make("DEV-001", tags=("demo",))
        _make("DEV-002", tags=("other",))
        cases, unknown = select_cases(REGISTRY, ["DEV-002", "demo", "DEV-0"])
        # 选例结果统一按 order/id 排序，不保留 token 的输入顺序
        self.assertEqual([c.id for c in cases], ["DEV-001", "DEV-002"])
        self.assertEqual(unknown, [])

    def test_select_unknown_token(self):
        _make("DEV-001")
        cases, unknown = select_cases(REGISTRY, ["nope"])
        self.assertEqual(cases, [])
        self.assertEqual(unknown, ["nope"])

    def test_disabled_not_selected_by_default(self):
        _make("DEV-001", enabled=False)
        self.assertEqual(select_cases(REGISTRY, ["DEV-001"])[0], [])
        self.assertEqual(
            len(select_cases(REGISTRY, ["DEV-001"], include_disabled=True)[0]), 1
        )

    def test_plan_detects_lock_conflict(self):
        a = _make("T-001", locks=("res-a",))
        b = _make("T-002", locks=("res-a",))
        rows, conflicts = plan_cases([a, b])
        self.assertEqual(len(rows), 2)
        self.assertEqual(conflicts, [("res-a", "T-001", "T-002")])

    def test_discover_skips_underscore_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "good.py").write_text(
                "from openfct import BaseCase, register\n"
                "@register('D-001')\n"
                "class Good(BaseCase):\n"
                "    def run(self, ctx):\n"
                "        return None\n",
                encoding="utf-8",
            )
            (root / "_template.py").write_text("this is not python\n", encoding="utf-8")
            loaded, errors = discover_cases(root)
            self.assertEqual(loaded, ["good.py"])
            self.assertEqual(errors, [])
            self.assertIn("D-001", REGISTRY)

    def test_discover_into_custom_registry(self):
        from pathlib import Path

        reset_registry()
        custom = Registry()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "case.py").write_text(
                "from openfct import BaseCase, register\n"
                "@register('CUSTOM-001')\n"
                "class Good(BaseCase):\n"
                "    def run(self, ctx):\n"
                "        return None\n",
                encoding="utf-8",
            )
            loaded, errors = discover_cases(root, registry=custom)
            self.assertEqual(loaded, ["case.py"])
            self.assertEqual(errors, [])
        self.assertIn("CUSTOM-001", custom)
        self.assertNotIn("CUSTOM-001", REGISTRY)


if __name__ == "__main__":
    unittest.main()
