"""一次测试的编排层。

入口（CLI / GUI / API）只跟 Session 打交道；配置、选例、判据、执行、
落库、报告、事件都在它内部串起来。这样换入口不用重写编排逻辑。
"""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .case import BaseCase, CaseContext, ContextFactory
from .channel import Channel, MockChannel, NullChannel
from .config import case_filter_rules, load_config
from .criteria import apply_criteria, validate_criteria_config
from .db import add_case, begin_run, finish_run, init_db
from .models import CaseResult, Status
from .registry import (
    REGISTRY,
    Registry,
    case_matches_rule,
    discover_cases,
    filter_cases_by_config,
    plan_cases,
    select_cases,
)
from .report import aggregate_status, render_markdown, render_text, save_markdown
from .runner import Runner
from .schema import validate_case_config


@dataclass
class SessionOptions:
    case_dirs: list[Path] = field(default_factory=list)
    case_tokens: list[str] = field(default_factory=list)
    select_all: bool = False
    config_path: Path | None = None
    db_path: Path | None = None
    report_path: Path | None = None
    stop_on_fail: bool = False
    include_disabled: bool = False
    include_human: bool = False
    mock_responses: list[str] = field(default_factory=list)
    validate_config: bool = True
    use_db: bool = True
    parallel: int = 1
    preflight_abort: bool = True
    channel_factory: Callable[[], Channel] | None = None
    context_factory: ContextFactory | None = None


@dataclass
class Plan:
    cases: list[type[BaseCase]] = field(default_factory=list)
    rows: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    #: 被 config.run.enabled_cases/disabled_cases 过滤掉的用例 id
    skipped: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


@dataclass
class RunResult:
    status: Status
    cases: list[CaseResult] = field(default_factory=list)
    duration: float = 0.0
    run_id: int | None = None
    error: str = ""
    environment_error: bool = False
    interrupted: bool = False

    @property
    def passed(self) -> int:
        return sum(1 for item in self.cases if item.status is Status.PASS)


Listener = Callable[[str, dict[str, Any]], None]


def _transcript_text(ctx: CaseContext) -> str:
    return "\n".join(text for _kind, text in ctx.transcript)


class Session:
    def __init__(
        self,
        options: SessionOptions,
        *,
        registry: Registry | None = None,
        channel: Channel | None = None,
    ) -> None:
        self.opts = options
        self.registry = registry if registry is not None else REGISTRY
        self.cfg: dict[str, Any] = {}
        self.plan: Plan | None = None
        self.result: RunResult | None = None
        self._listeners: dict[str, list[Listener]] = {}
        self.channel = channel if channel is not None else self._make_channel()
        self.listener_errors: list[str] = []

    # -- 事件 ---------------------------------------------------------------
    def on(self, event: str, fn: Listener) -> None:
        self._listeners.setdefault(event, []).append(fn)

    def emit(self, event: str, data: dict[str, Any]) -> None:
        for fn in list(self._listeners.get(event, [])):
            try:
                fn(event, data)
            except Exception as exc:
                self.listener_errors.append(
                    f"{event} 回调异常: {type(exc).__name__}: {exc}"
                )

    # -- 准备 ---------------------------------------------------------------
    def _make_channel(self) -> Channel:
        if self.opts.mock_responses:
            return MockChannel(list(self.opts.mock_responses))
        return NullChannel()

    def prepare(self) -> Plan:
        """发现 → 加载配置 → 选例 → 校验。纯离线，不碰硬件、不写库。"""
        plan = Plan()
        _loaded, errors = discover_cases(
            *self.opts.case_dirs, verbose=False, registry=self.registry
        )
        plan.errors.extend(f"用例加载失败: {name}: {reason}" for name, reason in errors)

        try:
            self.cfg = load_config(self.opts.config_path)
        except (OSError, ValueError) as exc:
            plan.errors.append(f"配置读取失败: {exc}")
            self.plan = plan
            return plan

        allow, deny = case_filter_rules(self.cfg)
        for key, rules in (("enabled_cases", allow), ("disabled_cases", deny)):
            for rule in rules:
                if not any(
                    case_matches_rule(cls, rule)
                    for cls in self.registry.values()
                ):
                    plan.errors.append(
                        f"config.run.{key} 未匹配任何用例: {rule}"
                    )

        tokens = (
            list(self.registry.keys())
            if self.opts.select_all
            else self.opts.case_tokens
        )
        cases, unknown = select_cases(
            self.registry,
            tokens,
            include_disabled=self.opts.include_disabled,
        )
        plan.errors.extend(f"未识别的用例: {token}" for token in unknown)
        if not self.opts.include_human:
            cases = [cls for cls in cases if not cls.human]
        cases, config_skipped = filter_cases_by_config(cases, self.cfg)
        plan.skipped.extend(config_skipped)
        if not cases and not config_skipped:
            plan.errors.append("没有可执行的用例")

        rows, conflicts = plan_cases(cases)
        plan.cases, plan.rows = cases, rows
        plan.errors.extend(
            f"{first} / {second} 资源锁冲突: {lock}" for lock, first, second in conflicts
        )
        if self.opts.validate_config:
            for cls in cases:
                for message in validate_case_config(self.cfg, cls):
                    plan.errors.append(f"{cls.id} 配置错误: {message}")
            plan.errors.extend(
                f"判据配置错误: {message}"
                for message in validate_criteria_config(self.cfg)
            )

        self.plan = plan
        return plan

    # -- 执行 ---------------------------------------------------------------
    def _judge(self, ctx: CaseContext) -> None:
        apply_criteria(ctx, ctx.case.id, _transcript_text(ctx))

    @staticmethod
    def _preflight_problems(cls: type[BaseCase], cfg: Mapping[str, Any]) -> list[str]:
        """调用用例声明的 preflight(cfg)，把 None/str/list 统一成问题列表。"""
        fn = getattr(cls, "preflight", None)
        if fn is None:
            return []
        raw = fn(cfg)
        if raw is None:
            return []
        if isinstance(raw, str):
            return [raw] if raw.strip() else []
        if isinstance(raw, (list, tuple)):
            return [str(item).strip() for item in raw if str(item).strip()]
        return [str(raw)]

    def run(self) -> RunResult:
        plan = self.plan or self.prepare()
        if not plan.ok:
            self.result = RunResult(
                status=Status.ERROR, error="; ".join(plan.errors)
            )
            return self.result

        started = time.monotonic()
        run_id: int | None = None
        results: list[CaseResult] = []
        error = ""
        interrupted = False

        self.emit(
            "run_start",
            {
                "case_ids": [cls.id for cls in plan.cases],
                "count": len(plan.cases),
                "stop_on_fail": bool(self.opts.stop_on_fail),
            },
        )

        # 环境预检：默认整批中止；适配器可改为只跳过受影响的用例。
        problems: list[str] = []
        preflight_skips: dict[str, str] = {}
        for cls in plan.cases:
            try:
                items = self._preflight_problems(cls, self.cfg)
            except Exception as exc:
                reason = f"{cls.id} 预检异常: {type(exc).__name__}: {exc}"
                if self.opts.preflight_abort:
                    problems.append(reason)
                else:
                    preflight_skips[cls.id] = reason
                continue
            reasons = [f"{cls.id}: {item}" for item in items]
            if reasons and not self.opts.preflight_abort:
                preflight_skips[cls.id] = "; ".join(reasons)
            else:
                problems.extend(reasons)
        if problems:
            self.emit(
                "run_end",
                {
                    "status": Status.ERROR.value,
                    "count": 0,
                    "run_id": None,
                    "duration": 0.0,
                    "error": "; ".join(problems),
                    "aborted": "preflight",
                },
            )
            self.result = RunResult(
                status=Status.ERROR,
                duration=time.monotonic() - started,
                error="; ".join(problems),
                environment_error=True,
            )
            return self.result

        try:
            if self.opts.use_db:
                init_db(self.opts.db_path)
                run_id = begin_run(
                    {"cases": [cls.id for cls in plan.cases]}, self.opts.db_path
                )
            runner = Runner(
                self.channel,
                self.cfg,
                stop_on_fail=self.opts.stop_on_fail,
                validate_config=self.opts.validate_config,
                judge=self._judge,
                emit=self.emit,
                context_factory=self.opts.context_factory,
            )
            if self.opts.parallel > 1:
                factory = self.opts.channel_factory or (lambda: self._make_channel())
                results = runner.run_parallel(
                    plan.cases,
                    factory,
                    stop_on_fail=self.opts.stop_on_fail,
                    preflight_skips=preflight_skips,
                )
            else:
                results = runner.run(plan.cases, preflight_skips=preflight_skips)
            if run_id is not None:
                for seq, result in enumerate(results):
                    add_case(run_id, result, seq, self.opts.db_path)
        except KeyboardInterrupt:
            interrupted = True
            error = "中断: KeyboardInterrupt（已跑完的用例照常汇总）"
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
        finally:
            duration = time.monotonic() - started
            status = Status.ERROR if (error or interrupted) else aggregate_status(results)
            if run_id is not None:
                try:
                    finish_run(run_id, status.value, duration, self.opts.db_path)
                except Exception as exc:
                    suffix = f"finish_run 异常: {type(exc).__name__}: {exc}"
                    error = f"{error}; {suffix}" if error else suffix
                    status = Status.ERROR

        if self.opts.report_path is not None:
            try:
                save_markdown(results, self.opts.report_path)
            except OSError as exc:
                suffix = f"报告写入失败: {type(exc).__name__}: {exc}"
                error = f"{error}; {suffix}" if error else suffix
                status = Status.ERROR

        self.result = RunResult(
            status=status,
            cases=results,
            duration=duration,
            run_id=run_id,
            error=error,
            interrupted=interrupted,
        )
        self.emit(
            "run_end",
            {
                "status": status.value,
                "count": len(results),
                "run_id": run_id,
                "duration": round(duration, 3),
                "error": error,
                "interrupted": interrupted,
            },
        )
        return self.result

    # -- 报告 ---------------------------------------------------------------
    def render_text(self) -> str:
        return render_text(self.result.cases if self.result else [])

    def render_markdown(self) -> str:
        return render_markdown(self.result.cases if self.result else [])


__all__ = ["Plan", "RunResult", "Session", "SessionOptions"]
