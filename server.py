"""FormPilot MCP Server 入口（FastMCP）。

宿主（TRAE / Cursor / Claude …）加载本文件即获得两个工具：
  - list_templates(): 列出可用表单模板
  - fill_form(template_id, fields): 按模板填表并导出文件

LLM 由宿主 Agent 调用；本服务只做 Schema 校验 + 适配器导出（零迁移、无服务器）。
"""
from __future__ import annotations

import os
import sys
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from mcp.server.fastmcp import FastMCP
from src.adapters import get_adapter
from src.core import schema, validator

OUTPUT_DIR = os.path.join(HERE, "samples", "outputs")

mcp = FastMCP("formpilot")


@mcp.tool()
def list_templates() -> list:
    """列出所有可用表单模板（id / 名称 / 部门 / 格式）。"""
    return schema.list_templates()


@mcp.tool()
def fill_form(template_id: str, fields: Any) -> str:
    """按模板填表并导出文件。

    Args:
        template_id: 模板 id（由 list_templates 获取）。
        fields: 已映射的结构化字段值。
                单行：dict（键 = 字段 key，由宿主 Agent 从自然语言映射得到）；
                多行（批量生成整张表）：list[dict]，每个元素一行记录。
    """
    tmpl = schema.load_template(template_id)
    if not tmpl:
        return f"错误：找不到模板 {template_id}（先用 list_templates 查看可用模板）"
    if isinstance(fields, dict):
        rows = [fields]
    elif isinstance(fields, list):
        rows = fields
    else:
        return "错误：fields 需为单行 dict 或多行 list[dict]"
    ok, rows_valid, errors = validator.validate_rows(tmpl, rows)
    if not ok:
        return "校验未通过：\n" + "\n".join(errors)
    try:
        adapter = get_adapter(tmpl.get("adapter", "excel"))
    except KeyError as e:
        return f"错误：{e}"
    try:
        path = adapter.export(tmpl, rows_valid, OUTPUT_DIR)
    except NotImplementedError as e:
        return f"适配器尚未实现：{e}"
    except Exception as e:  # noqa: BLE001
        return f"导出失败：{e}"
    return f"已生成文件：{path}（共 {len(rows_valid)} 行数据）"


if __name__ == "__main__":
    mcp.run()
