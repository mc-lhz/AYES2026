"""适配器包：注册所有可用适配器。

每个部门的导出格式一个适配器（Excel / Word / PDF / 在线 / 问卷星）。
新增适配器：继承 base.Adapter，实现 export()，并在此注册。
"""
from __future__ import annotations

from .base import Adapter, get_adapter, register, registry
from .excel import ExcelAdapter

# 已实现
register("excel", ExcelAdapter)

# 待团队并行实现的适配器（明日 8 人分工填充）
from . import word, pdf, online, wenjuan  # noqa: F401  (各模块内含 register 调用)

__all__ = ["Adapter", "registry", "register", "get_adapter", "ExcelAdapter"]
