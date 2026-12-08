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

from .channel import Channel
from .models import Status
from .session import RunResult, Session, SessionOptions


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
    use_db: bool = True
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

    @property
    def ok(self) -> bool:
        return self.result is not None and self.result.status is Status.PASS


@dataclass
class BatchResult:
    steps: list[StepOutcome] = field(default_factory=list)

    @property
    def status(self) -> Status:
        statuses = [s.result.status for s in self.steps if s.result is not None]
        if any(s.error for s in self.steps) or Status.ERROR in statuses:
            return Status.ERROR
        if not statuses or any(item is Status.FAIL for item in statuses):
            if any(item is Status.FAIL for item in statuses):
                return Status.FAIL
            return Status.SKIP
        if all(item is Status.SKIP for item in statuses):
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
                use_db=bool(item.get("use_db", True)),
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


def run_batch(
    steps: Iterable[BatchStep],
    *,
    channel_factory: Callable[[], Channel] | None = None,
    registry=None,
    no_pause: bool = False,
    print_progress: bool = True,
) -> BatchResult:
    """顺序执行各步骤，返回汇总结果。步骤之间相互独立、失败不中断。"""
    outcome = BatchResult()
    for index, step in enumerate(steps, 1):
        if print_progress:
            print(f"\n[{index}] {step.label}")
        _pause(step, no_pause)
        options = SessionOptions(
            case_dirs=list(step.case_dirs),
            case_tokens=list(step.case_tokens),
            select_all=step.select_all,
            include_human=step.include_human,
            include_disabled=step.include_disabled,
            stop_on_fail=step.stop_on_fail,
            validate_config=step.validate_config,
            use_db=step.use_db,
            config_path=step.config_path,
            db_path=step.db_path,
            report_path=step.report_path,
            mock_responses=list(step.mock_responses),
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
) -> BatchResult:
    return run_batch(
        load_batch(path),
        channel_factory=channel_factory,
        registry=registry,
        no_pause=no_pause,
    )


__all__ = [
    "BatchResult",
    "BatchStep",
    "StepOutcome",
    "load_batch",
    "run_batch",
    "run_batch_file",
]
