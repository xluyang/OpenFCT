"""TAP 导出：轻量 CI 文本协议。"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from .models import CaseResult, Status


def render_tap(results: Iterable[CaseResult]) -> str:
    items = list(results)
    lines = ["TAP version 13", f"1..{len(items)}"]
    for index, result in enumerate(items, 1):
        name = f"{result.case_id} - {result.title}".strip()
        if result.status is Status.PASS:
            lines.append(f"ok {index} - {name}")
        elif result.status is Status.SKIP:
            reason = result.error or "跳过"
            lines.append(f"ok {index} - {name} # SKIP {reason}")
        else:
            kind = "ERROR" if result.status is Status.ERROR else "FAIL"
            detail = result.error or next(
                (f"{c.name}: {c.detail}" for c in result.checks if not c.ok), ""
            )
            lines.append(f"not ok {index} - {name} # {kind} {detail}")
    return "\n".join(lines) + "\n"


def save_tap(results: Iterable[CaseResult], path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_tap(results), encoding="utf-8")
    return target


__all__ = ["render_tap", "save_tap"]
