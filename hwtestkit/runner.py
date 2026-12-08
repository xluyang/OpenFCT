"""执行器：跑一条或一批用例，派生状态，隔离失败。"""

from __future__ import annotations

import time
import traceback
from typing import Any, Callable, Iterable, Mapping

from .case import CaseContext
from .channel import Channel, NullChannel
from .models import CaseResult, SkipCase, Status
from .schema import validate_case_config


class Runner:
    def __init__(
        self,
        channel: Channel | None = None,
        cfg: Mapping[str, Any] | None = None,
        *,
        stop_on_fail: bool = False,
        verbose: bool = False,
        validate_config: bool = True,
    ) -> None:
        self.channel = channel or NullChannel()
        self.cfg = dict(cfg or {})
        self.stop_on_fail = bool(stop_on_fail)
        self.verbose = bool(verbose)
        self.validate_config = bool(validate_config)
        self.on_result: Callable[[CaseResult], None] | None = None
        self.results: list[CaseResult] = []

    def run(self, cases: Iterable[type]) -> list[CaseResult]:
        self.results = []
        needs_channel = any(
            bool(getattr(cls, "needs_transport", True)) for cls in cases
        )
        opened = False
        try:
            if needs_channel:
                self.channel.open()
                opened = True
            for cls in cases:
                result = self.run_one(cls)
                self.results.append(result)
                if self.on_result is not None:
                    self.on_result(result)
                if self.stop_on_fail and result.status in (Status.FAIL, Status.ERROR):
                    break
        finally:
            if opened:
                self.channel.close()
        return self.results

    def run_one(self, cls: type) -> CaseResult:
        started = time.monotonic()
        if self.validate_config:
            errors = validate_case_config(self.cfg, cls)
            if errors:
                return CaseResult(
                    case_id=getattr(cls, "id", cls.__name__),
                    title=getattr(cls, "title", cls.__name__),
                    status=Status.ERROR,
                    error="配置校验失败: " + "; ".join(errors),
                    duration=time.monotonic() - started,
                )

        case = cls()
        ctx = CaseContext(self.channel, self.cfg, case)
        status = Status.PASS
        error = ""

        try:
            case.setup(ctx)
            case.run(ctx)
        except SkipCase as exc:
            status, error = Status.SKIP, str(exc)
        except Exception as exc:  # 一条用例异常不能拖垮后续
            status = Status.ERROR
            error = f"{type(exc).__name__}: {exc}"
            if self.verbose:
                traceback.print_exc()
        finally:
            try:
                case.teardown(ctx)
            except Exception as exc:
                ctx.log(f"teardown 异常: {exc}")
                if self.verbose:
                    traceback.print_exc()

        duration = time.monotonic() - started
        if status is Status.PASS:
            if not ctx.checks:
                status, error = Status.SKIP, error or "用例没有产生任何 check"
            elif any(not check.ok for check in ctx.checks):
                status = Status.FAIL

        return CaseResult(
            case_id=case.id,
            title=case.title,
            status=status,
            checks=ctx.checks,
            duration=duration,
            error=error,
            notes=ctx.notes,
            transcript=ctx.transcript,
        )


__all__ = ["Runner"]
