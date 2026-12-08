"""配置加载：主配置 + 可选的本地覆盖。

凭据等私有信息只放在 `*.local.json`，主配置留占位符；本地文件不进版本库。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def _deep_update(base: dict[str, Any], extra: dict[str, Any]) -> None:
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    """读取配置；同名的 `.local.json` 会覆盖其中的字段。"""
    if path is None:
        return {}
    config_path = Path(path)
    if not config_path.is_file():
        raise FileNotFoundError(f"配置文件不存在: {config_path}")

    data = json.loads(config_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("配置文件顶层必须是 JSON 对象")

    local_path = config_path.with_name(f"{config_path.stem}.local{config_path.suffix}")
    if local_path.is_file():
        local = json.loads(local_path.read_text(encoding="utf-8"))
        if isinstance(local, dict):
            _deep_update(data, local)
    return data


__all__ = ["load_config"]
