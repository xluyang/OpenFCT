"""判据引擎：设备只报事实，主机按配置下结论。

协议行（设备 stdout）：
    MEASURE {"schema":1,"case":"DEMO-001","metrics":{"value":42}}

判据写在 config.criteria.cases.<CASE ID>。没有配判据的用例不走这里，
由用例自己在 run() 里调用 ctx.check()。
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .case import CaseContext


_MEASURE_RE = re.compile(r"^\s*MEASURE\s+(\{.*\})\s*$")
_COMPARE_OPS = frozenset({">", ">=", "<", "<=", "==", "!=", "contains", "true", "false"})


def parse_measures(output: str, case_id: str) -> dict[str, Any] | None:
    """摘出某条用例的测量事实。多行合并，同名 metric 以最后一行为准。

    没有任何合法 MEASURE 行时返回 None —— 调用方不能把"没上报"当成"合格"。
    """
    metrics: dict[str, Any] = {}
    found = False
    for line in (output or "").splitlines():
        match = _MEASURE_RE.match(line)
        if not match:
            continue
        try:
            record = json.loads(match.group(1))
        except (ValueError, TypeError):
            continue
        if not isinstance(record, Mapping):
            continue
        if record.get("schema") != 1 or record.get("case") != case_id:
            continue
        found = True
        got = record.get("metrics") or {}
        if isinstance(got, Mapping):
            metrics.update(got)
    return metrics if found else None


def criteria_for(cfg: Mapping[str, Any] | None, case_id: str) -> list[dict] | None:
    """取该用例的判据表；没配返回 None。"""
    section = (cfg or {}).get("criteria") or {}
    cases = section.get("cases") or {}
    items = cases.get(case_id)
    if not items:
        return None
    return [dict(item) for item in items if isinstance(item, Mapping)]


def _compare(got: Any, op: str, want: Any) -> bool:
    if op in (">", ">=", "<", "<="):
        a, b = float(got), float(want)
        return {">": a > b, ">=": a >= b, "<": a < b, "<=": a <= b}[op]
    if op in ("==", "!="):
        try:
            a, b = float(got), float(want)
        except (TypeError, ValueError):
            sa, sb = str(got), str(want)
            return sa == sb if op == "==" else sa != sb
        return a == b if op == "==" else a != b
    if op == "contains":
        return str(want) in str(got)
    if op == "true":
        if not isinstance(got, bool):
            raise ValueError(f"true/false 判据只接受布尔值，实际是 {type(got).__name__}")
        return got
    if op == "false":
        if not isinstance(got, bool):
            raise ValueError(f"true/false 判据只接受布尔值，实际是 {type(got).__name__}")
        return not got
    raise ValueError(f"未知判据运算符: {op}")


def evaluate(criterion: Mapping[str, Any], metrics: Mapping[str, Any]) -> tuple[bool, str]:
    """按一条判据判定，返回 `(是否通过, 说明)`。"""
    metric = str(criterion.get("metric") or "")
    op = str(criterion.get("op") or "")
    want = criterion.get("value")

    if not metric or not op:
        return False, "判据缺 metric/op（检查 config.criteria）"
    if op not in _COMPARE_OPS:
        return False, f"未知判据运算符: {op}"
    if metric not in metrics or metrics[metric] is None:
        return False, f"缺测量值 {metric}（设备未上报）"

    got = metrics[metric]
    try:
        ok = _compare(got, op, want)
    except (ValueError, TypeError) as exc:
        return False, f"判据无法计算：{metric}={got!r} {op} {want!r}（{exc}）"
    return bool(ok), f"实测 {metric}={got}，要求 {op} {want}"


def validate_criteria_config(cfg: Mapping[str, Any] | None) -> list[str]:
    """预检 criteria 配置的结构与运算符，返回错误列表。

    开跑前发现问题，而不是让每条用例在设备上才暴露配置拼写错误。
    """
    if not cfg or "criteria" not in cfg:
        return []
    section = cfg.get("criteria")
    if section is None:
        return []
    if not isinstance(section, Mapping):
        return ["criteria 必须是对象"]
    cases = section.get("cases")
    if cases is None:
        return []
    if not isinstance(cases, Mapping):
        return ["criteria.cases 必须是对象"]

    errors: list[str] = []
    for case_id, items in cases.items():
        path = f"criteria.cases.{case_id}"
        if not isinstance(items, list):
            errors.append(f"{path} 必须是数组")
            continue
        for index, item in enumerate(items):
            item_path = f"{path}[{index}]"
            if not isinstance(item, Mapping):
                errors.append(f"{item_path} 必须是对象")
                continue
            metric = str(item.get("metric") or "")
            op = str(item.get("op") or "")
            if not metric:
                errors.append(f"{item_path}: 缺 metric")
            if op not in _COMPARE_OPS:
                errors.append(f"{item_path}: 未知运算符 {op!r}")
            elif op not in ("true", "false") and "value" not in item:
                errors.append(f"{item_path}: 缺 value")
    return errors


def apply_criteria(ctx: CaseContext, case_id: str, output: str) -> bool:
    """把判据逐条记成 ctx.check()。返回是否走了判据路径。"""
    rules = criteria_for(ctx.cfg, case_id)
    if rules is None:
        return False
    metrics = parse_measures(output, case_id)
    for rule in rules:
        ok, detail = evaluate(rule, metrics or {})
        title = str(rule.get("title") or rule.get("metric") or "判据")
        ctx.check(title, ok, detail)
    return True


__all__ = [
    "apply_criteria",
    "criteria_for",
    "evaluate",
    "parse_measures",
    "validate_criteria_config",
]
