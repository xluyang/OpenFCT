"""JUnit XML 导出：让 openfct 结果直接进 CI 展示。"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Iterable
from pathlib import Path

from .models import CaseResult, Status


def _case_element(result: CaseResult) -> ET.Element:
    case = ET.Element(
        "testcase",
        {
            "name": result.case_id,
            "classname": "openfct",
            "time": f"{result.duration:.3f}",
        },
    )
    if result.title:
        case.set("description", result.title)
    if result.status is Status.FAIL:
        message = "; ".join(
            f"{check.name}: {check.detail}" for check in result.checks if not check.ok
        ) or result.error or "用例存在未通过的检查"
        ET.SubElement(case, "failure", {"message": message, "type": "check_failed"})
    elif result.status is Status.ERROR:
        ET.SubElement(
            case, "error", {"message": result.error or "用例执行异常", "type": "runtime_error"}
        )
    elif result.status is Status.SKIP:
        ET.SubElement(case, "skipped", {"message": result.error or "跳过"})
    notes = "\n".join(result.notes)
    if notes:
        ET.SubElement(case, "system-out").text = notes
    return case


def render_junit(results: Iterable[CaseResult], suite_name: str = "openfct") -> str:
    """把一批用例结果渲染成 JUnit XML 文本。"""
    items = list(results)
    suite = ET.Element(
        "testsuite",
        {
            "name": suite_name,
            "tests": str(len(items)),
            "failures": str(sum(1 for r in items if r.status is Status.FAIL)),
            "errors": str(sum(1 for r in items if r.status is Status.ERROR)),
            "skipped": str(sum(1 for r in items if r.status is Status.SKIP)),
            "time": f"{sum(r.duration for r in items):.3f}",
        },
    )
    for result in items:
        suite.append(_case_element(result))
    return ET.tostring(suite, encoding="unicode", xml_declaration=False)


def save_junit(
    results: Iterable[CaseResult], path: str | Path, suite_name: str = "openfct"
) -> Path:
    """渲染并写入 JUnit XML，返回文件路径。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_junit(results, suite_name), encoding="utf-8")
    return target


__all__ = ["render_junit", "save_junit"]
