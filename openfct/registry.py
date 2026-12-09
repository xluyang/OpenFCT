"""用例注册与选例。

入口不维护用例名单：用例用 @register 自报字段，框架负责发现、点名和排序。
"""

from __future__ import annotations

import importlib.util
import sys
from collections.abc import Callable, Iterable, Mapping
from contextvars import ContextVar
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .config import case_filter_rules

if TYPE_CHECKING:
    from .case import BaseCase


class Registry(dict[str, type["BaseCase"]]):
    """用例注册表。继承 dict，保持 `REGISTRY[id]` 等既有用法不变。"""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        # 每个注册表记住自己已加载过的文件路径，避免长驻进程里跨项目污染。
        self.loaded_paths: set[str] = set()


REGISTRY = Registry()
_ACTIVE_REGISTRY: ContextVar[Registry | None] = ContextVar(
    "openfct_active_registry", default=None
)


def register(
    id: str,
    title: str = "",
    tags: Iterable[str] = (),
    enabled: bool = True,
    *,
    budget: float | None = None,
    locks: Iterable[str] = (),
    human: bool = False,
) -> Callable[[type[BaseCase]], type[BaseCase]]:
    """把用例类登记进全局注册表。id 必须稳定唯一。"""

    def deco(cls: type[BaseCase]) -> type[BaseCase]:
        target = _ACTIVE_REGISTRY.get()
        if target is None:
            target = REGISTRY
        cls.id = id
        cls.title = title or cls.__name__
        cls.tags = tuple(tags)
        cls.enabled = bool(enabled)
        cls.budget = budget
        cls.locks = tuple(locks)
        cls.human = bool(human)
        if id in target:
            raise ValueError(f"用例 id 重复: {id}")
        target[id] = cls
        return cls

    return deco


def reset_registry() -> None:
    """清空注册表与已加载路径。仅供单测使用。"""
    REGISTRY.clear()
    REGISTRY.loaded_paths.clear()


def discover_cases(
    *dirs: str | Path, verbose: bool = False, registry: Registry | None = None
) -> tuple[list[str], list[tuple[str, str]]]:
    """导入目录下的用例文件，触发 @register。

    文件名以下划线开头的视为模板，不加载。单个文件报错不影响其他文件，
    错误以 `(文件名, 原因)` 返回，由入口决定是否显示。
    """
    loaded: list[str] = []
    errors: list[tuple[str, str]] = []
    target = registry if registry is not None else REGISTRY

    for directory in dirs:
        root = Path(directory)
        if not root.is_dir():
            continue
        for path in sorted(root.glob("*.py")):
            if path.name.startswith("_"):
                continue
            resolved = str(path.resolve())
            if resolved in target.loaded_paths:
                continue
            module_name = f"openfct_user_case_{abs(hash(resolved))}"
            try:
                spec = importlib.util.spec_from_file_location(module_name, path)
                if spec is None or spec.loader is None:
                    raise ImportError("无法构造模块加载器")
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                token = _ACTIVE_REGISTRY.set(target)
                try:
                    spec.loader.exec_module(module)
                finally:
                    _ACTIVE_REGISTRY.reset(token)
                target.loaded_paths.add(resolved)
                loaded.append(path.name)
            except Exception as exc:  # 一条坏用例不能拖垮整个发现过程
                sys.modules.pop(module_name, None)
                errors.append((path.name, f"{type(exc).__name__}: {exc}"))

    if verbose and loaded:
        print(f"[*] 已加载用例文件: {', '.join(loaded)}")
    for name, reason in errors:
        print(f"[!] 加载用例文件 {name} 失败: {reason}")
    return loaded, errors


def order_cases(cases: Iterable[type[BaseCase]]) -> list[type[BaseCase]]:
    """按 order 升序，同值按 id 字典序兜底。"""
    return sorted(cases, key=lambda cls: (getattr(cls, "order", 999), cls.id))


def select_cases(
    registry: Mapping[str, type[BaseCase]],
    tokens: Iterable[str],
    *,
    include_disabled: bool = False,
) -> tuple[list[type[BaseCase]], list[str]]:
    """点名选例：精确 id → 标签 → id 前缀；返回 (用例列表, 未识别 token)。"""
    picked: list[str] = []
    unknown: list[str] = []
    lowered = {cid.lower(): cid for cid in registry}

    for raw in tokens:
        for token in str(raw).split(","):
            token = token.strip()
            if not token:
                continue
            key = token.lower()
            if key in lowered:
                picked.append(lowered[key])
                continue
            by_tag = [
                cid
                for cid, cls in registry.items()
                if key in (str(tag).lower() for tag in cls.tags)
            ]
            if by_tag:
                picked.extend(by_tag)
                continue
            by_prefix = [cid for cid in registry if cid.lower().startswith(key)]
            if by_prefix:
                picked.extend(by_prefix)
                continue
            unknown.append(token)

    seen: set[str] = set()
    ordered_ids: list[str] = []
    for cid in picked:
        if cid not in seen:
            seen.add(cid)
            ordered_ids.append(cid)
    classes = [
        registry[cid]
        for cid in ordered_ids
        if include_disabled or bool(getattr(registry[cid], "enabled", True))
    ]
    return order_cases(classes), unknown


def case_matches_rule(cls: type[BaseCase], rule: str) -> bool:
    """用例是否命中一条 id / 标签 / 前缀规则。"""
    token = str(rule).lower()
    case_id = str(getattr(cls, "id", "")).lower()
    if case_id == token or case_id.startswith(token):
        return True
    return any(str(tag).lower() == token for tag in (getattr(cls, "tags", ()) or ()))


def filter_cases_by_config(
    cases: Iterable[type[BaseCase]], cfg: Mapping[str, Any] | None
) -> tuple[list[type[BaseCase]], list[str]]:
    """按 config.run.enabled_cases/disabled_cases 过滤，返回 (保留, 被过滤的 id)。

    enabled 留空 = 全部允许；disabled 再从中扣除。无规则时原样返回，
    保证旧配置零行为变化。
    """
    items = list(cases)
    allow, deny = case_filter_rules(cfg)
    if not allow and not deny:
        return items, []
    kept = [
        cls
        for cls in items
        if (not allow or any(case_matches_rule(cls, rule) for rule in allow))
        and not any(case_matches_rule(cls, rule) for rule in deny)
    ]
    kept_ids = {str(getattr(cls, "id", "")) for cls in kept}
    skipped = [
        str(getattr(cls, "id", cls.__name__))
        for cls in items
        if str(getattr(cls, "id", "")) not in kept_ids
    ]
    return kept, skipped


def plan_cases(
    cases: Iterable[type[BaseCase]],
) -> tuple[list[dict[str, Any]], list[tuple[str, str, str]]]:
    """生成计划表，并列出同批冲突的资源锁 `(锁名, 先占用者, 后占用者)`。"""
    rows: list[dict[str, Any]] = []
    holders: dict[str, str] = {}
    conflicts: list[tuple[str, str, str]] = []

    for cls in cases:
        row: dict[str, Any] = {
            "case_id": cls.id,
            "title": cls.title,
            "order": getattr(cls, "order", 999),
            "budget": getattr(cls, "budget", None),
            "tags": list(getattr(cls, "tags", ())),
            "locks": list(getattr(cls, "locks", ())),
            "human": bool(getattr(cls, "human", False)),
        }
        rows.append(row)
        for lock in row["locks"]:
            if lock in holders:
                conflicts.append((lock, holders[lock], cls.id))
            else:
                holders[lock] = cls.id
    return rows, conflicts


__all__ = [
    "REGISTRY",
    "Registry",
    "case_matches_rule",
    "discover_cases",
    "filter_cases_by_config",
    "order_cases",
    "plan_cases",
    "register",
    "reset_registry",
    "select_cases",
]
