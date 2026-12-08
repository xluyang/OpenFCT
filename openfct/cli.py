"""命令行入口：只做参数解析和退出码，编排逻辑在 Session。"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from ._selftest import selftest
from .junit import save_junit
from .models import Status
from .session import Session, SessionOptions
from .tap import save_tap


def _default_case_dirs() -> list[Path]:
    if Path("cases").is_dir():
        return [Path("cases")]
    if Path("examples/cases").is_dir():
        return [Path("examples/cases")]
    return []


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="openfct", description="硬件测试框架")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--cases-dir", action="append", help="用例目录，可重复；默认 cases 或 examples/cases"
    )
    parser.add_argument("--case", action="append", default=[], help="点名 id / 标签 / 前缀，可重复")
    parser.add_argument("--all", action="store_true", help="运行所有启用的用例")
    parser.add_argument("--config", help="JSON 配置文件")
    parser.add_argument("--db", default="results.db", help="SQLite 结果库路径")
    parser.add_argument("--report", help="Markdown 报告输出路径")
    parser.add_argument("--junit", help="JUnit XML 输出路径（供 CI）")
    parser.add_argument("--tap", help="TAP 输出路径（供 CI）")
    parser.add_argument("--batch", help="批次配置文件（JSON，batch.steps 清单）")
    parser.add_argument("--no-pause", action="store_true", help="批次步骤之间不等待回车")
    parser.add_argument("--no-db", action="store_true", help="不落库")
    parser.add_argument("--stop-on-fail", action="store_true")
    parser.add_argument("--parallel", type=int, default=1, help="并行执行的最大用例数")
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


def _options(args: argparse.Namespace) -> SessionOptions:
    return SessionOptions(
        case_dirs=[Path(p) for p in args.cases_dir] if args.cases_dir else _default_case_dirs(),
        case_tokens=list(args.case),
        select_all=bool(args.all or (args.plan and not args.case)),
        config_path=Path(args.config) if args.config else None,
        db_path=Path(args.db) if args.db else None,
        report_path=Path(args.report) if args.report else None,
        stop_on_fail=bool(args.stop_on_fail),
        include_disabled=bool(args.include_disabled),
        include_human=bool(args.include_human),
        mock_responses=list(args.mock),
        use_db=not args.no_db,
        parallel=int(args.parallel),
    )


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.selftest:
        return selftest(verbose=args.verbose)

    if args.batch:
        from .batch import run_batch_file

        batch_result = run_batch_file(args.batch, no_pause=args.no_pause)
        for step in batch_result.steps:
            if step.result is not None:
                print(
                    f"  {step.result.status.value:5s} {step.step.label}  "
                    f"{len(step.result.cases)} 条"
                )
            else:
                print(f"  ERROR   {step.step.label}  {step.error}")
        if batch_result.status is Status.PASS:
            return 0
        return 1

    opts = _options(args)

    if args.list:
        from .registry import REGISTRY, discover_cases

        discover_cases(*opts.case_dirs, verbose=False)
        for case_id, cls in sorted(REGISTRY.items()):
            print(
                f"{case_id:<16} {cls.title}  tags={','.join(cls.tags)}  enabled={cls.enabled}"
            )
        return 0

    session = Session(opts)
    plan = session.prepare()

    if args.plan:
        for row in plan.rows:
            budget = row["budget"] if row["budget"] is not None else "-"
            print(
                f"{row['order']:>4}  {row['case_id']:<16} {row['title']} "
                f"预算={budget}s 标签={','.join(row['tags'])}"
            )
        total = sum(row["budget"] or 0 for row in plan.rows)
        print(f"共 {len(plan.rows)} 条，预计 {total:.0f}s")
        for message in plan.errors:
            print(f"[!] {message}")
        return 0 if plan.ok else 2

    if not plan.ok:
        for message in plan.errors:
            print(f"[!] {message}")
        return 2

    def show(event: str, data: dict[str, object]) -> None:
        print(
            f"  {data['status']}  {str(data['case_id']):<16} "
            f"{data['passed']}/{data['total']} 项"
        )

    session.on("case_end", show)
    result = session.run()
    print()
    print(session.render_text())
    if result.error:
        print(f"[!] 运行失败: {result.error}")
    for message in session.listener_errors:
        print(f"[!] {message}")
    if opts.report_path is not None:
        print(f"报告: {opts.report_path}")
    if args.junit:
        path = save_junit(result.cases, args.junit)
        print(f"JUnit: {path}")
    if args.tap:
        path = save_tap(result.cases, args.tap)
        print(f"TAP: {path}")
    if result.environment_error:
        return 2
    if result.interrupted:
        return 130
    return 0 if result.status is Status.PASS else 1


if __name__ == "__main__":
    raise SystemExit(main())
