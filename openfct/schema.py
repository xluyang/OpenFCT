"""用例参数声明与配置校验。

只校验"case 专属参数"这一类配置；全局环境和判据不归这里管。
设计意图是**统一归属与命名，不统一参数形态**：每条 case 自己声明需要哪些键，
框架负责在开跑前校验，拼错字段不用等到测试跑一半才发现。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

_MISSING = object()


@dataclass(frozen=True)
class Param:
    """一个 case 参数的声明。

    type      期望类型；bool 与 int 严格区分，float 接受 int
    required  是否必填；有 default 时即使 required=True 也不算缺失
    default   缺值时的默认值（_MISSING 表示没有默认值）
    choices   允许的取值集合
    minimum   数值下限（含）
    maximum   数值上限（含）
    """

    type: type | tuple[type, ...] | None = None
    required: bool = True
    default: Any = _MISSING
    choices: tuple[Any, ...] | None = None
    minimum: float | None = None
    maximum: float | None = None
    description: str = ""

    @property
    def has_default(self) -> bool:
        return self.default is not _MISSING


def _type_name(expected: type | tuple[type, ...]) -> str:
    if isinstance(expected, tuple):
        return " / ".join(t.__name__ for t in expected)
    return expected.__name__


def _check_type(value: Any, expected: type | tuple[type, ...] | None) -> bool:
    if expected is None:
        return True
    types = expected if isinstance(expected, tuple) else (expected,)
    for item in types:
        if item is bool:
            if isinstance(value, bool):
                return True
        elif item is int:
            if isinstance(value, int) and not isinstance(value, bool):
                return True
        elif item is float:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return True
        elif isinstance(value, item):
            return True
    return False


def section_path(cls: type) -> str:
    """该 case 专属参数在 config 里的路径。"""
    configured = getattr(cls, "config_section", "")
    if configured:
        return str(configured)
    return f"cases.{getattr(cls, 'id', '')}.params"


def _section(cfg: Mapping[str, Any] | None, cls: type) -> tuple[str, Any]:
    path = section_path(cls)
    node: Any = cfg or {}
    for part in path.split("."):
        if not isinstance(node, Mapping) or part not in node:
            return path, _MISSING
        node = node[part]
    return path, node


def spec_of(cls: type) -> dict[str, Param]:
    """把 case 上的 params_schema 规范化成 {键: Param}。"""
    raw = getattr(cls, "params_schema", None) or {}
    if not isinstance(raw, Mapping):
        raise TypeError(f"{cls.__name__}.params_schema 必须是 dict")
    return {
        str(key): value if isinstance(value, Param) else Param(type=value)
        for key, value in raw.items()
    }


def validate_case_config(cfg: Mapping[str, Any] | None, cls: type) -> list[str]:
    """返回配置错误列表；空列表表示通过。不抛异常，便于批量汇总。"""
    try:
        spec = spec_of(cls)
    except TypeError as exc:
        return [str(exc)]
    path, node = _section(cfg, cls)

    if node is _MISSING:
        if any(p.required and not p.has_default for p in spec.values()):
            return [f"缺配置段 {path}"]
        return []
    if not isinstance(node, Mapping):
        return [f"{path} 必须是对象，实际是 {type(node).__name__}"]

    errors: list[str] = []
    values = dict(node)

    for key, param in spec.items():
        if key not in values:
            if param.required and not param.has_default:
                errors.append(f"{path}.{key}: 必填参数缺失")
            continue
        value = values[key]
        if not _check_type(value, param.type):
            errors.append(
                f"{path}.{key}: 期望 {_type_name(param.type) if param.type else '任意类型'}，"
                f"实际 {type(value).__name__}"
            )
            continue
        if param.choices is not None and value not in param.choices:
            errors.append(f"{path}.{key}: 取值 {value!r} 不在 {param.choices!r}")
        if param.minimum is not None or param.maximum is not None:
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if param.minimum is not None and value < param.minimum:
                    errors.append(f"{path}.{key}: {value} 小于下限 {param.minimum}")
                if param.maximum is not None and value > param.maximum:
                    errors.append(f"{path}.{key}: {value} 大于上限 {param.maximum}")

    for key in values:
        if key.startswith("_"):
            continue
        if key not in spec:
            errors.append(f"{path}.{key}: 未在 params_schema 中声明（拼写错误？）")
    return errors


def resolve_params(cfg: Mapping[str, Any] | None, cls: Any) -> dict[str, Any]:
    """取出参数并填入默认值。假定已通过校验；不校验、不抛异常。"""
    spec = spec_of(cls)
    _path, node = _section(cfg, cls)
    values = dict(node) if isinstance(node, Mapping) else {}
    return {
        key: values[key] if key in values else param.default
        for key, param in spec.items()
        if key in values or param.has_default
    }


__all__ = ["Param", "resolve_params", "section_path", "spec_of", "validate_case_config"]
