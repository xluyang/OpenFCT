"""三级结果落库：run / case / check。

只依赖标准库 sqlite3。完整命令输出留在用例的 transcript 里，以 JSON 存储。
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from .models import CaseResult

DEFAULT_DB = Path("results.db")
SCHEMA_VERSION = 1


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    target = Path(path or DEFAULT_DB)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def _connection(path: str | Path | None = None) -> Iterator[sqlite3.Connection]:
    """提交事务并真正关闭连接（Windows 上句柄不关会锁住文件）。"""
    conn = connect(path)
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(path: str | Path | None = None) -> None:
    with _connection(path) as conn:
        current = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if current > SCHEMA_VERSION:
            raise RuntimeError(
                f"结果库 schema 版本 {current} 高于框架支持的 {SCHEMA_VERSION}，"
                "请升级 openfct 后再打开"
            )
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at   TEXT NOT NULL,
                finished_at  TEXT,
                status       TEXT,
                case_count   INTEGER NOT NULL DEFAULT 0,
                duration     REAL NOT NULL DEFAULT 0,
                meta         TEXT NOT NULL DEFAULT '{}'
            );
            CREATE TABLE IF NOT EXISTS cases (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
                seq         INTEGER NOT NULL,
                case_id     TEXT NOT NULL,
                title       TEXT NOT NULL DEFAULT '',
                status      TEXT NOT NULL,
                duration    REAL NOT NULL DEFAULT 0,
                error       TEXT NOT NULL DEFAULT '',
                notes       TEXT NOT NULL DEFAULT '[]',
                transcript  TEXT NOT NULL DEFAULT '[]'
            );
            CREATE TABLE IF NOT EXISTS checks (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                case_row_id  INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
                seq          INTEGER NOT NULL,
                name         TEXT NOT NULL,
                ok           INTEGER NOT NULL,
                detail       TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS idx_cases_run ON cases(run_id);
            CREATE INDEX IF NOT EXISTS idx_checks_case ON checks(case_row_id);
            """
        )
        if current < SCHEMA_VERSION:
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def begin_run(
    meta: Mapping[str, Any] | None = None, path: str | Path | None = None
) -> int:
    with _connection(path) as conn:
        cur = conn.execute(
            "INSERT INTO runs(started_at, meta) VALUES (?, ?)",
            (
                datetime.now().isoformat(timespec="seconds"),
                json.dumps(dict(meta or {}), ensure_ascii=False),
            ),
        )
        assert cur.lastrowid is not None
        return int(cur.lastrowid)


def add_case(
    run_id: int,
    result: CaseResult,
    seq: int,
    path: str | Path | None = None,
) -> int:
    with _connection(path) as conn:
        cur = conn.execute(
            """INSERT INTO cases
               (run_id, seq, case_id, title, status, duration, error, notes, transcript)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                run_id,
                seq,
                result.case_id,
                result.title,
                result.status.value,
                result.duration,
                result.error,
                json.dumps(result.notes, ensure_ascii=False),
                json.dumps(result.transcript, ensure_ascii=False),
            ),
        )
        assert cur.lastrowid is not None
        case_row_id = int(cur.lastrowid)
        conn.executemany(
            """INSERT INTO checks (case_row_id, seq, name, ok, detail)
               VALUES (?, ?, ?, ?, ?)""",
            [
                (case_row_id, index, check.name, int(bool(check.ok)), check.detail)
                for index, check in enumerate(result.checks)
            ],
        )
        return case_row_id


def finish_run(
    run_id: int, status: str, duration: float, path: str | Path | None = None
) -> None:
    with _connection(path) as conn:
        conn.execute(
            """UPDATE runs
               SET finished_at=?, status=?, duration=?,
                   case_count=(SELECT COUNT(*) FROM cases WHERE run_id=?)
               WHERE id=?""",
            (datetime.now().isoformat(timespec="seconds"), status, duration, run_id, run_id),
        )


def query_runs(limit: int = 200, path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connection(path) as conn:
        rows = conn.execute(
            "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]


def query_cases(run_id: int, path: str | Path | None = None) -> list[dict[str, Any]]:
    with _connection(path) as conn:
        rows = conn.execute(
            "SELECT * FROM cases WHERE run_id=? ORDER BY seq", (run_id,)
        ).fetchall()
        return [dict(row) for row in rows]


def query_checks(
    case_row_id: int, path: str | Path | None = None
) -> list[dict[str, Any]]:
    with _connection(path) as conn:
        rows = conn.execute(
            "SELECT * FROM checks WHERE case_row_id=? ORDER BY seq", (case_row_id,)
        ).fetchall()
        return [dict(row) for row in rows]


__all__ = [
    "SCHEMA_VERSION",
    "add_case",
    "begin_run",
    "connect",
    "finish_run",
    "init_db",
    "query_cases",
    "query_checks",
    "query_runs",
]
