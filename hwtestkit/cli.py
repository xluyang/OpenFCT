"""命令行入口：不碰硬件即可 --list / --plan / --selftest。"""

from __future__ import annotations

import argparse
import time
from pathlib import Path
from typing import Sequence

from . import __version__
from ._selftest import selftest
from .channel import MockChannel, NullChannel
from .config import load_config
from .db import add_case, begin_run, finish_run, init_db
from .models import Status
from .registry import REGISTRY, discover_cases, plan_cases, select_cases
from .report import aggregate_status, render_text, save_markdown
from .runner import Runner
from .schema import validate_case_config


def _default_case_dirs() -> list[Path]:
    if Path("cases").is_dir():
        return [Path("cases")]
    if Path("examples/cases").is_dir():
        return [Path("examples/cases")]
    return []


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hwtestkit", description="硬件测试框架（文档骨架阶段，接口为目标形态）"
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--cases-dir", action="append", help="用例目录，可重复；默认 cases 或 examples/cases"
    )
    parser.add_argument("--case", action="append", default=[], help="点名 id / 标签 / 前缀，可重复")
    parser.add_argument("--all", action="store_true", help="运行所有启用的用例")
    parser.add_argument("--config", help="JSON 配置文件")
    parser.add_argument("--db", default="results.db", help="SQLite 结果库路径")
    parser.add_argument("--report", help="Markdown 报告输出路径")
    parser.add_argument("--no-db", action="store_true", help="不落库")
    parser.add_argument("--stop-on-fail", action="store_true")
    parser.add_argument("--include-disabled", action="store_true")
    parser.add_argument("--include-human", action="store_true")
    parser.add_argument(
        "--mock", action="append", default=[], help="模拟通道的回复，用于离线演示"
    )
    parser.add_argument("--list", action="store_true", help="列出已发现的用例")
    parser.add_argument("--plan", action="store_true", help="打印执行计划")
    parser.add_argument("--selftest", action="store_true", help="框架自检，不碰硬件")
    parser.add_argument("--verbose", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.selftest:
        return selftest(verbose=args.verbose)

    dirs = [Path(p) for p in args.cases_dir] if args.cases_dir else _default_case_dirs()
    discover_cases(*dirs, verbose=args.verbose)

    try:
        cfg = load_config(args.config)
    except (OSError, ValueError) as exc:
        print(f"[!] 配置读取失败: {exc}")
        return 2

    if args.list:
        for case_id, cls in sorted(REGISTRY.items()):
            tags = ",".join(cls.tags)
            print(f"{case_id:<16} {cls.title}  tags={tags}  enabled={cls.enabled}")
        return 0

    if args.plan:
        cases, _ = select_cases(
            REGISTRY, REGISTRY.keys(), include_disabled=args.include_disabled
        )
        if not args.include_human:
            cases = [cls for cls in cases if not cls.human]
        rows, conflicts = plan_cases(cases)
        for row in rows:
            budget = row["budget"] if row["budget"] is not None else "-"
            print(
                f"{row['order']:>4}  {row['case_id']:<16} {row['title']} "
                f"预算={budget}s 标签={','.join(row['tags'])}"
            )
        total = sum(row["budget"] or 0 for row in rows)
        print(f"共 {len(rows)} 条，预计 {total:.0f}s")
        config_errors = [
            (cls.id, message)
            for cls in cases
            for message in validate_case_config(cfg, cls)
        ]
        for case_id, message in config_errors:
            print(f"[!] {case_id} 配置错误: {message}")
        for lock, first, second in conflicts:
            print(f"[!] 资源锁冲突 {lock}: {first} / {second}")
        return 1 if (conflicts or config_errors) else 0

    if args.all:
        tokens: list[str] = list(REGISTRY.keys())
    elif args.case:
        tokens = args.case
    else:
        print("[!] 请用 --case 点名，或 --all / --list / --plan / --selftest")
        return 2

    cases, unknown = select_cases(
        REGISTRY, tokens, include_disabled=args.include_disabled
    )
    if not args.include_human:
        cases = [cls for cls in cases if not cls.human]
    if unknown:
        print(f"[!] 未识别的用例: {', '.join(unknown)}")
        return 2
    if not cases:
        print("[!] 没有可执行的用例")
        return 2

    config_errors = [
        (cls.id, message) for cls in cases for message in validate_case_config(cfg, cls)
    ]
    if config_errors:
        for case_id, message in config_errors:
            print(f"[!] {case_id} 配置错误: {message}")
        return 2

    channel = MockChannel(list(args.mock)) if args.mock else NullChannel()
    runner = Runner(
        channel, cfg, stop_on_fail=args.stop_on_fail, verbose=args.verbose
    )

    def show(result: object) -> None:
        print("  " + result.summary())  # type: ignore[attr-defined]
        if args.verbose:
            for check in result.checks:  # type: ignore[attr-defined]
                print(f"    {check}")

    runner.on_result = show  # type: ignore[assignment]

    started = time.monotonic()
    run_id = None
    if not args.no_db:
        init_db(args.db)
        run_id = begin_run({"cases": [cls.id for cls in cases]}, args.db)

    results = runner.run(cases)
    duration = time.monotonic() - started

    if run_id is not None:
        for seq, result in enumerate(results):
            add_case(run_id, result, seq, args.db)
        finish_run(run_id, aggregate_status(results).value, duration, args.db)

    print()
    print(render_text(results))
    if args.report:
        path = save_markdown(results, args.report)
        print(f"报告: {path}")
    return 0 if aggregate_status(results) is Status.PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
