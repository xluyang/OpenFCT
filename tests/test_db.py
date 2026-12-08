import tempfile
import unittest
from pathlib import Path

from openfct import CaseResult, Check, Status
from openfct.db import (
    SCHEMA_VERSION,
    add_case,
    begin_run,
    finish_run,
    init_db,
    query_cases,
    query_checks,
    query_runs,
)
from openfct.db import connect


class TestDb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "results.db"

    def tearDown(self):
        self.tmp.cleanup()

    def test_three_level_roundtrip(self):
        init_db(self.db)
        run_id = begin_run({"mode": "test"}, self.db)
        result = CaseResult(
            case_id="DEMO-001",
            title="示例",
            status=Status.FAIL,
            checks=[Check("a", True), Check("b", False, "原因")],
            duration=1.5,
            error="one failed",
            notes=["日志"],
            transcript=[("SEND", "ping")],
        )
        row_id = add_case(run_id, result, 0, self.db)
        finish_run(run_id, "FAIL", 1.5, self.db)

        runs = query_runs(path=self.db)
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["status"], "FAIL")
        self.assertEqual(runs[0]["case_count"], 1)

        cases = query_cases(run_id, self.db)
        self.assertEqual(len(cases), 1)
        self.assertEqual(cases[0]["case_id"], "DEMO-001")
        self.assertEqual(cases[0]["notes"], '["日志"]')
        self.assertEqual(row_id, cases[0]["id"])

        checks = query_checks(row_id, self.db)
        self.assertEqual(len(checks), 2)
        self.assertEqual([c["ok"] for c in checks], [1, 0])
        self.assertEqual(checks[1]["detail"], "原因")

    def test_foreign_keys_enforced(self):
        init_db(self.db)
        run_id = begin_run(path=self.db)
        case_row_id = add_case(
            run_id, CaseResult("C-1", "t", Status.PASS), 0, self.db
        )
        conn = connect(self.db)
        self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        conn.execute("DELETE FROM runs WHERE id = ?", (run_id,))
        conn.commit()
        conn.close()
        self.assertEqual(query_cases(run_id, self.db), [])
        self.assertEqual(query_checks(case_row_id, self.db), [])

    def test_schema_version_set(self):
        init_db(self.db)
        conn = connect(self.db)
        self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], SCHEMA_VERSION)
        conn.close()


if __name__ == "__main__":
    unittest.main()
