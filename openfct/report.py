"""结果汇总与报告渲染。"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from .models import CaseResult, Status


def aggregate_status(results: Iterable[CaseResult]) -> Status:
    """批次状态：任一 ERROR → ERROR；否则 FAIL → FAIL；否则 SKIP → SKIP。"""
    items = list(results)
    if not items:
        return Status.SKIP
    statuses = {item.status for item in items}
    if Status.ERROR in statuses:
        return Status.ERROR
    if Status.FAIL in statuses:
        return Status.FAIL
    if Status.SKIP in statuses:
        return Status.SKIP
    return Status.PASS


def render_text(results: Iterable[CaseResult], title: str = "测试结果") -> str:
    items = list(results)
    lines = [title, "=" * 68]
    lines.extend(item.summary() for item in items)
    lines.append("-" * 68)
    counts = {status.value: 0 for status in Status}
    for item in items:
        counts[item.status.value] += 1
    line = "  ".join(f"{key} {value}" for key, value in counts.items())
    lines.append(f"{line}   总计 {len(items)}")
    return "\n".join(lines)


def render_markdown(results: Iterable[CaseResult], title: str = "测试报告") -> str:
    items = list(results)
    lines = [
        f"# {title}",
        "",
        "| CASE ID | 测试项 | 状态 | 通过项 | 耗时(s) | 说明 |",
        "|---|---|---|---:|---:|---|",
    ]
    for item in items:
        details = [item.error] if item.error else []
        details.extend(
            f"{check.name}: {check.detail}" if check.detail else check.name
            for check in item.checks
            if not check.ok
        )
        detail = "; ".join(details).replace("|", "\\|")
        lines.append(
            f"| {item.case_id} | {item.title} | {item.status.value} | "
            f"{item.passed}/{len(item.checks)} | {item.duration:.1f} | {detail} |"
        )
    lines.append("")
    lines.append(f"批次结论：**{aggregate_status(items).value}**")
    return "\n".join(lines) + "\n"


def save_markdown(
    results: Iterable[CaseResult], path: str | Path, title: str = "测试报告"
) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_markdown(results, title), encoding="utf-8")
    return target


__all__ = ["aggregate_status", "render_markdown", "render_text", "save_markdown"]
