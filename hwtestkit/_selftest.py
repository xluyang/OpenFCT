"""框架自检：用内存通道验证内核链路，不碰任何真实硬件。"""

from __future__ import annotations

import tempfile
from pathlib import Path

from .case import BaseCase
from .channel import MockChannel
from .criteria import evaluate, parse_measures
from .db import add_case, begin_run, finish_run, init_db, query_cases, query_checks
from .models import Status
from .report import aggregate_status
from .runner import Runner


class _SelfCheckCase(BaseCase):
    id = "SELF-000"
    title = "框架自检"
    tags = ("selftest",)

    def run(self, ctx: object) -> None:  # type: ignore[override]
        ctx.log("自检开始")  # type: ignore[attr-defined]
        ctx.send("ping")  # type: ignore[attr-defined]
        out = ctx.recv(0.01)  # type: ignore[attr-defined]
        ctx.check("模拟通道可收发", out == "pong", out)  # type: ignore[attr-defined]
        ctx.check("配置可读", ctx.cfg.get("selftest") is True,  # type: ignore[attr-defined]
                  str(ctx.cfg.get("selftest")))  # type: ignore[attr-defined]


class _SkipCase(BaseCase):
    id = "SELF-001"
    title = "跳过路径"

    def run(self, ctx: object) -> None:  # type: ignore[override]
        ctx.skip("环境不具备")  # type: ignore[attr-defined]


class _ErrorCase(BaseCase):
    id = "SELF-002"
    title = "异常路径"

    def run(self, ctx: object) -> None:  # type: ignore[override]
        raise RuntimeError("boom")


class _NoCheckCase(BaseCase):
    id = "SELF-003"
    title = "无判定路径"

    def run(self, ctx: object) -> None:  # type: ignore[override]
        return None


def selftest(verbose: bool = False) -> int:
    outcomes: list[tuple[str, bool]] = []

    def check(name: str, ok: bool) -> None:
        outcomes.append((name, bool(ok)))

    channel = MockChannel(["pong"])
    runner = Runner(channel, {"selftest": True}, verbose=verbose)
    result = runner.run([_SelfCheckCase])[0]
    check("执行器产出 PASS", result.status is Status.PASS)
    check("判定逐条记录", len(result.checks) == 2 and all(c.ok for c in result.checks))
    check("通道打开后关闭", not channel.opened)

    check("SKIP 派生", runner.run_one(_SkipCase).status is Status.SKIP)
    error = runner.run_one(_ErrorCase)
    check("异常转 ERROR", error.status is Status.ERROR and "boom" in error.error)
    check("无 check 不判 PASS", runner.run_one(_NoCheckCase).status is Status.SKIP)
    check("失败不中断后续", len(runner.run([_SelfCheckCase, _ErrorCase])) == 2)
    stop = Runner(MockChannel(["pong"]), stop_on_fail=True).run(
        [_ErrorCase, _SelfCheckCase]
    )
    check("stop_on_fail 提前停止", len(stop) == 1)

    raw = 'MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":42,"missing":null}}'
    metrics = parse_measures(f"noise\n{raw}\n", "DEMO-001")
    check("MEASURE 事实解析", metrics is not None and metrics.get("value") == 42)
    check("错 case 被忽略", parse_measures(raw, "OTHER") is None)
    ok, _detail = evaluate({"metric": "value", "op": ">=", "value": 1}, metrics or {})
    check("判据计算", ok)
    bad, _detail = evaluate({"metric": "missing", "op": ">=", "value": 1}, metrics or {})
    check("null 判 FAIL", not bad)

    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "results.db"
        init_db(db)
        run_id = begin_run({"mode": "selftest"}, db)
        add_case(run_id, result, 0, db)
        finish_run(run_id, aggregate_status([result]).value, 0.1, db)
        rows = query_cases(run_id, db)
        checks = query_checks(rows[0]["id"], db) if rows else []
        check("三级落库可回查", len(rows) == 1 and len(checks) == 2)

    print("[selftest] 框架自检")
    for name, ok in outcomes:
        print(f"  {'OK' if ok else 'NG'}  {name}")
    passed = sum(1 for _, ok in outcomes if ok)
    print(f"[selftest] {passed}/{len(outcomes)} 通过")
    return 0 if passed == len(outcomes) else 1


__all__ = ["selftest"]
