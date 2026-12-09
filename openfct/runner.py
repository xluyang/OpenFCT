"""执行器：跑一条或一批用例，派生状态，隔离失败。"""

from __future__ import annotations

import threading
import time
import traceback
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .case import CaseContext, ContextFactory, Emitter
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
        judge: Callable[[CaseContext], None] | None = None,
        emit: Emitter | None = None,
        context_factory: ContextFactory | None = None,
    ) -> None:
        self.channel = channel if channel is not None else NullChannel()
        self.cfg = dict(cfg or {})
        self.stop_on_fail = bool(stop_on_fail)
        self.verbose = bool(verbose)
        self.validate_config = bool(validate_config)
        self.context_factory: ContextFactory = (
            context_factory if context_factory is not None else CaseContext
        )
        self.judge = judge
        self.emit = emit or (lambda _event, _data: None)
        self.on_result: Callable[[CaseResult], None] | None = None
        self.results: list[CaseResult] = []
        self._emit_errors: list[str] = []

    def run(
        self,
        cases: Iterable[type],
        preflight_skips: Mapping[str, str] | None = None,
    ) -> list[CaseResult]:
        cases = list(cases)
        preflight_skips = preflight_skips or {}
        self.results = []
        needs_channel = any(
            bool(getattr(cls, "needs_transport", True)) for cls in cases
        )
        opened = False
        raised = False
        try:
            if needs_channel:
                # 先标记“尝试打开”，部分打开的连接失败时 finally 也会尝试关闭。
                opened = True
                ok = self.channel.open()
                if ok is False:
                    raise RuntimeError("通道打开失败: open() 返回 False")
            for cls in cases:
                result = self.run_one(
                    cls,
                    preflight_skip=preflight_skips.get(getattr(cls, "id", "")),
                )
                self.results.append(result)
                try:
                    if self.on_result is not None:
                        self.on_result(result)
                except Exception as exc:  # 观察者回调不能中断批次
                    result.notes.append(
                        f"on_result 回调异常: {type(exc).__name__}: {exc}"
                    )
                if self.stop_on_fail and result.status in (Status.FAIL, Status.ERROR):
                    break
        except BaseException:
            raised = True
            raise
        finally:
            if opened:
                try:
                    self.channel.close()
                except Exception:
                    if not raised:
                        raise
                    # 原始异常优先；关闭异常不覆盖它
        return self.results

    def run_parallel(
        self,
        cases: Iterable[type],
        channel_factory: Callable[[], Channel],
        stop_on_fail: bool = False,
        preflight_skips: Mapping[str, str] | None = None,
    ) -> list[CaseResult]:
        """并行执行一批用例。

        每条用例独立开通道；声明了资源锁的用例在获取全部锁（按字典序）
        后才开始。结果按传入顺序返回；stop_on_fail 停止时，未执行的
        用例不产生结果。
        """
        items = list(cases)
        preflight_skips = preflight_skips or {}
        locks: dict[str, threading.Lock] = {}
        for cls in items:
            for name in getattr(cls, "locks", ()) or ():
                locks.setdefault(str(name), threading.Lock())
        stop = threading.Event()
        slots: list[CaseResult | None] = [None] * len(items)

        def worker(index: int, cls: type) -> None:
            if stop.is_set():
                return
            acquired: list[threading.Lock] = []
            try:
                for name in sorted(getattr(cls, "locks", ()) or ()):
                    lock = locks[str(name)]
                    lock.acquire()
                    acquired.append(lock)
                channel = channel_factory()
                try:
                    ok = channel.open()
                    if ok is False:
                        raise RuntimeError("通道打开失败: open() 返回 False")
                    sub = Runner(
                        channel,
                        self.cfg,
                        stop_on_fail=stop_on_fail,
                        verbose=self.verbose,
                        validate_config=self.validate_config,
                        judge=self.judge,
                        emit=self.emit,
                        context_factory=self.context_factory,
                    )
                    slots[index] = sub.run_one(
                        cls,
                        preflight_skip=preflight_skips.get(getattr(cls, "id", "")),
                    )
                finally:
                    channel.close()
            except Exception as exc:
                slots[index] = CaseResult(
                    case_id=getattr(cls, "id", cls.__name__),
                    title=getattr(cls, "title", cls.__name__),
                    status=Status.ERROR,
                    error=f"{type(exc).__name__}: {exc}",
                )
            finally:
                for lock in reversed(acquired):
                    lock.release()
                result = slots[index]
                if result is not None and result.status in (
                    Status.FAIL,
                    Status.ERROR,
                ):
                    stop.set()

        threads = [
            threading.Thread(target=worker, args=(index, cls))
            for index, cls in enumerate(items)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return [result for result in slots if result is not None]

    def run_one(self, cls: type, *, preflight_skip: str | None = None) -> CaseResult:
        started = time.monotonic()
        self._emit_errors = []
        case_id = getattr(cls, "id", cls.__name__)
        title = getattr(cls, "title", cls.__name__)
        case = None
        ctx = None
        status = Status.PASS
        error = ""

        self._emit("case_start", {"case_id": case_id, "title": title})
        try:
            if preflight_skip:
                status, error = Status.SKIP, preflight_skip
            elif self.validate_config:
                errors = validate_case_config(self.cfg, cls)
                if errors:
                    status, error = Status.ERROR, "配置校验失败: " + "; ".join(errors)
            if status is Status.PASS:
                case = cls()
                ctx = self.context_factory(
                    self.channel, self.cfg, case, emit=self._emit
                )
                case.setup(ctx)
                case.run(ctx)
                if self.judge is not None:
                    self.judge(ctx)  # 判据 check 计入状态派生
        except SkipCase as exc:
            status, error = Status.SKIP, str(exc)
        except Exception as exc:  # 一条用例异常不能拖垮后续
            status = Status.ERROR
            error = f"{type(exc).__name__}: {exc}"
            if self.verbose:
                traceback.print_exc()
        finally:
            if case is not None and ctx is not None:
                try:
                    case.teardown(ctx)
                except Exception as exc:
                    ctx.log(f"teardown 异常: {exc}")
                    if status is Status.PASS:
                        status, error = Status.ERROR, f"teardown 异常: {type(exc).__name__}: {exc}"
                    if self.verbose:
                        traceback.print_exc()

        duration = time.monotonic() - started
        if status is Status.PASS and ctx is not None:
            if not ctx.checks:
                status, error = Status.SKIP, error or "用例没有产生任何 check"
            elif any(not check.ok for check in ctx.checks):
                status = Status.FAIL

        result = CaseResult(
            case_id=case_id,
            title=title,
            status=status,
            checks=ctx.checks if ctx is not None else [],
            duration=duration,
            error=error,
            notes=(ctx.notes if ctx is not None else []),
            transcript=ctx.transcript if ctx is not None else [],
        )
        self._emit(
            "case_end",
            {
                "case_id": result.case_id,
                "status": result.status.value,
                "passed": result.passed,
                "total": len(result.checks),
                "duration": round(result.duration, 3),
                "error": result.error,
            },
        )
        if self._emit_errors:
            result.notes.extend(self._emit_errors)
        return result

    def _emit(self, event: str, data: dict[str, Any]) -> None:
        """事件回调异常只记录，不改变执行语义。"""
        try:
            self.emit(event, data)
        except Exception as exc:
            self._emit_errors.append(f"{event} 回调异常: {type(exc).__name__}: {exc}")


__all__ = ["Runner"]
