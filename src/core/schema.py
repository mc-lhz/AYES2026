"""表单模板 Schema 加载层。

模板是本地 JSON 文件（templates/ 目录），定义字段 / 类型 / 校验 / 目标适配器。
加一张新部门表格 = 在 templates/ 加一个 JSON 文件，不改代码。
"""
from __future__ import annotations

import json
import os
from typing import Any

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates")


def _load_one(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def list_template_files() -> list[str]:
    if not os.path.isdir(TEMPLATES_DIR):
        return []
    return [
        os.path.join(TEMPLATES_DIR, fn)
        for fn in sorted(os.listdir(TEMPLATES_DIR))
        if fn.endswith(".json")
    ]


def load_template(template_id: str) -> dict | None:
    """按 id 加载模板；找不到返回 None。"""
    for path in list_template_files():
        try:
            data = _load_one(path)
        except Exception:
            continue
        if data.get("id") == template_id:
            return data
    return None


def list_templates() -> list[dict]:
    """返回精简清单（id / name / department / adapter / description）。"""
    out: list[dict] = []
    for path in list_template_files():
        try:
            data = _load_one(path)
        except Exception:
            continue
        out.append(
            {
                "id": data.get("id"),
                "name": data.get("name"),
                "department": data.get("department"),
                "adapter": data.get("adapter"),
                "description": data.get("description", ""),
            }
        )
    return out
