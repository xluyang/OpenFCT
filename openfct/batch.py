"""配置驱动的批次编排。

一份 JSON 描述若干步骤，每步一次独立的 Session 执行（独立选例、独立
报告、独立落库），批处理只负责顺序执行与汇总。步骤之间默认不暂停；
`pause: true` 的步骤在交互终端下等回车（无人值守用 no_pause 关闭）。

配置示例：

    {
      "steps": [
        {"label": "外设", "cases": ["spi"], "report": "reports/01-spi.md"},
        {"label": "网络", "cases": ["wifi", "bt"], "stop_on_fail": true},
        {"label": "人工项", "cases": ["level"], "include_human": true, "pause": true}
      ]
    }
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .case import ContextFactory
from .channel import Channel
from .models import Status
from .session import Plan, RunResult, Session, SessionOptions


def _clean_label(label: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "-", label).strip("-")
    return cleaned or "step"


@dataclass
class BatchStep:
    label: str
    case_dirs: list[Path] = field(default_factory=list)
    case_tokens: list[str] = field(default_factory=list)
    select_all: bool = False
    include_human: bool = False
    include_disabled: bool = False
    stop_on_fail: bool = False
    pause: bool = False
    validate_config: bool = True
    use_db: bool | None = None
    config_path: Path | None = None
    db_path: Path | None = None
    report_path: Path | None = None
    junit_path: Path | None = None
    tap_path: Path | None = None
    mock_responses: list[str] = field(default_factory=list)


@dataclass
class StepOutcome:
    step: BatchStep
    result: RunResult | None = None
    error: str = ""
    excluded: bool = False

    @property
    def ok(self) -> bool:
        return self.result is not None and self.result.status is Status.PASS


@dataclass
class BatchResult:
    steps: list[StepOutcome] = field(default_factory=list)

    @property
    def status(self) -> Status:
        statuses = [
            s.result.status
            for s in self.steps
            if s.result is not None and not s.excluded
        ]
        if any(s.error for s in self.steps) or Status.ERROR in statuses:
            return Status.ERROR
        if Status.FAIL in statuses:
            return Status.FAIL
        if not statuses or Status.SKIP in statuses:
            return Status.SKIP
        return Status.PASS


def load_batch(path: str | Path) -> list[BatchStep]:
    """从 JSON 读取 batch.steps；不合法条目报 ValueError。"""
    file = Path(path)
    base = file.parent
    data = json.loads(file.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("批次配置顶层必须是 JSON 对象")
    raw = data.get("steps", data.get("batch", {}).get("steps", [])) if isinstance(data.get("batch"), dict) or "steps" in data else []
    if not isinstance(raw, list):
        raise ValueError("batch.steps 必须是数组")
    steps: list[BatchStep] = []
    for index, item in enumerate(raw, 1):
        if not isinstance(item, dict):
            raise ValueError(f"batch.steps[{index}] 必须是对象")
        label = str(item.get("label") or f"第 {index} 步")
        cases = item.get("cases") or []
        tokens = [str(token) for token in (cases.split(",") if isinstance(cases, str) else cases)]
        raw_dirs = item.get("case_dirs") or item.get("cases_dir") or []
        dirs = [
            (Path(p) if Path(p).is_absolute() else base / Path(p))
            for p in (raw_dirs.split(",") if isinstance(raw_dirs, str) else raw_dirs)
        ]
        def _resolve(value: Any) -> Path | None:
            if not value:
                return None
            candidate = Path(value)
            return candidate if candidate.is_absolute() else base / candidate

        steps.append(
            BatchStep(
                label=label,
                case_dirs=dirs,
                case_tokens=tokens,
                select_all=bool(item.get("all", False)),
                include_human=bool(item.get("include_human", False)),
                include_disabled=bool(item.get("include_disabled", False)),
                stop_on_fail=bool(item.get("stop_on_fail", False)),
                pause=bool(item.get("pause", False)),
                validate_config=bool(item.get("validate_config", True)),
                use_db=(
                    bool(item["use_db"])
                    if "use_db" in item
                    else None
                ),
                config_path=_resolve(item.get("config")),
                db_path=_resolve(item.get("db")),
                report_path=_resolve(item.get("report")),
                junit_path=_resolve(item.get("junit")),
                tap_path=_resolve(item.get("tap")),
                mock_responses=[str(r) for r in (item.get("mock") or [])],
            )
        )
    return steps


def _pause(step: BatchStep, no_pause: bool) -> None:
    if no_pause or not step.pause:
        return
    if sys.stdin is None or not sys.stdin.isatty():
        return
    try:
        input(f"\n>>> 步骤「{step.label}」继续请按回车 > ")
    except EOFError:
        pass


def _step_options(
    step: BatchStep,
    *,
    default_case_dirs: list[Path],
    config_path: Path | None,
    db_path: Path | None,
    use_db: bool,
    preflight_abort: bool,
    context_factory: ContextFactory | None,
) -> SessionOptions:
    return SessionOptions(
        case_dirs=list(step.case_dirs or default_case_dirs),
        case_tokens=list(step.case_tokens),
        select_all=step.select_all,
        include_human=step.include_human,
        include_disabled=step.include_disabled,
        stop_on_fail=step.stop_on_fail,
        validate_config=step.validate_config,
        use_db=use_db if step.use_db is None else step.use_db,
        preflight_abort=preflight_abort,
        config_path=step.config_path or config_path,
        db_path=step.db_path or db_path,
        report_path=step.report_path,
        mock_responses=list(step.mock_responses),
        context_factory=context_factory,
    )


def plan_batch(
    steps: Iterable[BatchStep],
    *,
    registry=None,
    case_dirs: Iterable[str | Path] | None = None,
    config_path: Path | None = None,
    preflight_abort: bool = True,
    context_factory: ContextFactory | None = None,
) -> list[tuple[BatchStep, Plan]]:
    """离线准备每个步骤，返回真实选例和配置过滤后的计划。"""
    default_dirs = [Path(path) for path in (case_dirs or [])]
    previews: list[tuple[BatchStep, Plan]] = []
    for step in steps:
        options = _step_options(
            step,
            default_case_dirs=default_dirs,
            config_path=config_path,
            db_path=None,
            use_db=False,
            preflight_abort=preflight_abort,
            context_factory=context_factory,
        )
        previews.append((step, Session(options, registry=registry).prepare()))
    return previews


def run_batch(
    steps: Iterable[BatchStep],
    *,
    channel_factory: Callable[[], Channel] | None = None,
    registry=None,
    no_pause: bool = False,
    print_progress: bool = True,
    case_dirs: Iterable[str | Path] | None = None,
    config_path: Path | None = None,
    db_path: Path | None = None,
    use_db: bool = True,
    preflight_abort: bool = True,
    context_factory: ContextFactory | None = None,
) -> BatchResult:
    """顺序执行各步骤，返回汇总结果。步骤之间相互独立、失败不中断。

    ``case_dirs`` / ``config_path`` / ``db_path`` 是步骤未单独指定时的默认值。
    用例过滤只由 Session 基于真实 Case 类执行，批次层不再猜测 token 语义。
    """
    outcome = BatchResult()
    default_dirs = [Path(path) for path in (case_dirs or [])]
    for index, step in enumerate(steps, 1):
        if print_progress:
            print(f"\n[{index}] {step.label}")
        _pause(step, no_pause)
        options = _step_options(
            step,
            default_case_dirs=default_dirs,
            config_path=config_path,
            db_path=db_path,
            use_db=use_db,
            preflight_abort=preflight_abort,
            context_factory=context_factory,
        )
        # 报告的路径在 Session 内使用，JUnit/TAP 由批处理在步骤结束后统一写。
        channel = channel_factory() if channel_factory is not None else None
        session = Session(options, registry=registry, channel=channel)
        plan = session.prepare()
        if not plan.ok:
            outcome.steps.append(StepOutcome(step, error="; ".join(plan.errors)))
            if print_progress:
                for message in plan.errors:
                    print(f"  [!] {message}")
            continue
        if not plan.cases and plan.skipped:
            skipped_result = RunResult(
                status=Status.SKIP,
                error="配置禁用: " + ", ".join(plan.skipped),
            )
            outcome.steps.append(StepOutcome(step, result=skipped_result, excluded=True))
            if print_progress:
                print(f"  [config-skip] {', '.join(plan.skipped)}")
            continue
        result = session.run()
        if print_progress:
            print(f"  {result.status.value}  {len(result.cases)} 条")
            if result.error:
                print(f"  [!] {result.error}")
        if step.junit_path is not None:
            from .junit import save_junit

            save_junit(result.cases, step.junit_path, suite_name=step.label)
        if step.tap_path is not None:
            from .tap import save_tap

            save_tap(result.cases, step.tap_path)
        outcome.steps.append(StepOutcome(step, result))
    return outcome


def run_batch_file(
    path: str | Path,
    *,
    channel_factory: Callable[[], Channel] | None = None,
    registry=None,
    no_pause: bool = False,
    case_dirs: Iterable[str | Path] | None = None,
    config_path: Path | None = None,
    db_path: Path | None = None,
    use_db: bool = True,
    preflight_abort: bool = True,
    context_factory: ContextFactory | None = None,
) -> BatchResult:
    return run_batch(
        load_batch(path),
        channel_factory=channel_factory,
        registry=registry,
        no_pause=no_pause,
        case_dirs=case_dirs,
        config_path=config_path,
        db_path=db_path,
        use_db=use_db,
        preflight_abort=preflight_abort,
        context_factory=context_factory,
    )


__all__ = [
    "BatchResult",
    "BatchStep",
    "StepOutcome",
    "load_batch",
    "plan_batch",
    "run_batch",
    "run_batch_file",
]
