"""用例基类与运行期上下文。"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from .channel import Channel, NullChannel
from .models import Check, SkipCase
from .schema import resolve_params

Emitter = Callable[[str, dict[str, Any]], None]

# 用例上下文的构造入口。项目要扩展 ctx 语义时（例如兼容旧用例的
# ctx.cmd()），把这个工厂传给 SessionOptions.context_factory 即可，
# 不需要改写 case / runner 模块里的全局绑定。
ContextFactory = Callable[..., "CaseContext"]


class CaseContext:
    """用例在运行时能拿到的一切：通道、配置、判定、记录。"""

    def __init__(
        self,
        channel: Channel | None,
        cfg: Mapping[str, Any] | None,
        case: BaseCase,
        emit: Emitter | None = None,
    ) -> None:
        self.channel = channel if channel is not None else NullChannel()
        self.cfg = dict(cfg or {})
        self.case = case
        self.emit = emit or (lambda _event, _data: None)
        self.params = resolve_params(self.cfg, case)
        self.checks: list[Check] = []
        self.notes: list[str] = []
        self.data: dict[str, Any] = {}
        self.transcript: list[tuple[str, str]] = []

    def send(self, data: str) -> None:
        self.channel.send(data)
        self.transcript.append(("SEND", data))

    def recv(self, timeout: float = 1.0) -> str:
        out = self.channel.recv(timeout)
        self.transcript.append(("RECV", out))
        return out

    def recv_until(self, terminator: str = "\n", timeout: float = 1.0) -> str:
        """读到完整一行为止；transcript 只记完整行，分片重组由 Channel 负责。"""
        out = self.channel.recv_until(terminator, timeout)
        self.transcript.append(("RECV", out))
        return out

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        entry = Check(name=name, ok=bool(ok), detail=detail)
        self.checks.append(entry)
        self.emit(
            "check",
            {
                "case_id": self.case.id,
                "name": entry.name,
                "ok": entry.ok,
                "detail": entry.detail,
            },
        )
        return bool(ok)

    def check_eq(self, name: str, got: Any, want: Any) -> bool:
        return self.check(f"{name} == {want}", got == want, f"实际 {got}")

    def check_in(self, name: str, got: Any, allowed: Iterable[Any]) -> bool:
        allowed = list(allowed)
        return self.check(f"{name} in {allowed}", got in allowed, f"实际 {got}")

    def check_contains(self, name: str, text: str, needle: str) -> bool:
        ok = needle in text
        return self.check(
            f"{name} 含 {needle!r}", ok, "" if ok else f"实际输出: {text[:120]!r}"
        )

    def skip(self, reason: str) -> None:
        raise SkipCase(reason)

    def log(self, msg: str) -> None:
        self.notes.append(msg)
        self.emit("log", {"case_id": self.case.id, "message": msg})

    def save(self, key: str, value: Any) -> None:
        self.data[key] = value

    def load(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)


class BaseCase(ABC):
    """用例基类。必须实现 run()，setup/teardown 按需覆写。"""

    id: str = ""
    title: str = ""
    tags: tuple[str, ...] = ()
    enabled: bool = True
    order: int = 999
    budget: float | None = None
    locks: tuple[str, ...] = ()
    human: bool = False
    needs_transport: bool = True

    @staticmethod
    def preflight(cfg: Mapping[str, Any] | None) -> list[str]:
        """开跑前的环境预检（类级调用，不实例化用例）。

        返回空列表表示就绪；返回字符串列表表示一条或多条“环境不成立”的
        原因。预检失败属于环境问题（本次没测成），不计入 FAIL/ERROR 判定，
        也不会让任何用例真正执行。需要检查串口占用、设备在线等条件的
        用例覆写它；不需要的用例保持默认（空列表）。
        """
        return []

    def setup(self, ctx: CaseContext) -> None:
        """前置准备。条件不满足时调用 ctx.skip()。"""
        return None

    @abstractmethod
    def run(self, ctx: CaseContext) -> None:
        """测试主体。判定都通过 ctx.check() 记录。"""

    def teardown(self, ctx: CaseContext) -> None:
        """收尾还原。即使 run 抛异常也会执行。"""
        return None


__all__ = ["BaseCase", "CaseContext", "ContextFactory"]
