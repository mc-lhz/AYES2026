"""FormPilot 工具包：模板加载、字段校验、导出适配器。

扁平化后的唯一辅助目录（替代原 src/core + src/adapters + src/templates）。
- schema:   模板 JSON 加载（utils/templates/*.json）
- validator: 字段类型 / 必填 / 默认值 / 最小值 / 计算字段校验
- adapters:  导出适配器注册表（Excel 已实现，Word/PDF/在线/问卷星为桩）
"""
from __future__ import annotations

from . import adapters, schema, validator

__all__ = ["schema", "validator", "adapters"]
