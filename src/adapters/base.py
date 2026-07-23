"""适配器基类与注册表。

每个部门的导出格式一个适配器。导出层是"多适配器并行"的关键：
8 个人可各认领一个格式，互不阻塞。
"""
from __future__ import annotations

import os
from typing import Any


class Adapter:
    format: str = ""  # 如 'xlsx'

    def export(self, template: dict, values: dict, output_dir: str) -> str:
        raise NotImplementedError

    def render_filename(self, template: dict, rows: list) -> str:
        import re

        values = rows[0] if rows else {}
        name = template.get(
            "output_filename", f"{template.get('name', 'output')}.{self.format}"
        )
        for k, v in values.items():
            name = name.replace("{{" + k + "}}", str(v) if v is not None else "")
        # 去掉未被替换的占位符（模板引用了未提供的字段）
        name = re.sub(r"\{\{.*?\}\}", "", name)
        name = name.strip(" _-")
        for ch in ':/\\*?"<>|':
            name = name.replace(ch, "_")
        return name


registry: dict[str, type[Adapter]] = {}


def register(name: str, cls: type[Adapter]) -> None:
    registry[name] = cls


def get_adapter(name: str) -> Adapter:
    if name not in registry:
        avail = ", ".join(sorted(registry)) or "(无)"
        raise KeyError(f"未注册适配器：{name}（可用：{avail}）")
    return registry[name]()
