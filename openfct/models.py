"""框架无关的结果模型。

一条用例的结果由若干条 check 组成；用例状态由执行器和 check 结果共同派生，
不允许用例自己写死 PASS。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Status(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    SKIP = "SKIP"


@dataclass
class Check:
    """一条可追溯的断言。"""

    name: str
    ok: bool
    detail: str = ""

    def __str__(self) -> str:
        mark = "OK" if self.ok else "NG"
        suffix = f"  ({self.detail})" if self.detail else ""
        return f"{mark:2s} {self.name}{suffix}"


@dataclass
class CaseResult:
    """一条用例的执行结果。"""

    case_id: str
    title: str
    status: Status
    checks: list[Check] = field(default_factory=list)
    duration: float = 0.0
    error: str = ""
    notes: list[str] = field(default_factory=list)
    transcript: list[tuple[str, str]] = field(default_factory=list)

    @property
    def passed(self) -> int:
        return sum(1 for check in self.checks if check.ok)

    def summary(self) -> str:
        return (
            f"{self.status.value:5s}  {self.case_id:<16s} "
            f"{self.passed}/{len(self.checks)} 项  {self.duration:.1f}s  {self.title}"
        )


class SkipCase(Exception):
    """用例主动跳过。reason 会记进结果，不算失败。"""


__all__ = ["CaseResult", "Check", "SkipCase", "Status"]
