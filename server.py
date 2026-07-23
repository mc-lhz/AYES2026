"""FormPilot MCP Server 入口（FastMCP）。

宿主（TRAE / Cursor / Claude …）加载本文件即获得以下工具：
  - list_templates():        列出可用表单模板
  - fill_form(...):          按预设模板填表并导出（生成新文件）
  - create_custom_table(...):当内容不符合任何预设时，模型用 JSON 自定义/修改表格并导出
  - append_rows(...):        向已存在的 Excel 文件追加新行（事后补录，不重生成）

LLM 由宿主 Agent 调用；本服务只做 Schema 校验 + 适配器导出（零迁移、无服务器）。
"""
from __future__ import annotations

import glob as _glob
import os
import sys
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

# MCP over stdio 必须用「每写即刷」的输出：管道下 Python 默认块缓冲，工具响应会
# 滞留在缓冲区，宿主（TRAE/Cursor 等）拿不到回包而“卡死”。reconfigure 不一定对
# FastMCP 运行时抓取到的 stdout 引用生效，故用强制 flush 的包装器兜底。
if not sys.stdout.isatty():
    class _FlushWriter:
        def __init__(self, stream):
            self._s = stream
        def write(self, data):
            self._s.write(data)
            self._s.flush()
        def flush(self):
            self._s.flush()
        def __getattr__(self, name):
            return getattr(self._s, name)
    sys.stdout = _FlushWriter(sys.stdout)
    sys.stderr = _FlushWriter(sys.stderr)

# 预导入 openpyxl：在 MCP 事件循环启动【之前】完成，避免工具调用期间（事件循环内）
# 惰性 import 触发死锁/卡死（实测 stdio 子进程在工具执行中 import openpyxl 会挂起）。
import openpyxl  # noqa: F401
from openpyxl import load_workbook  # 同上：模块级预导入，避免事件循环内惰性 import

from mcp.server.fastmcp import FastMCP
from utils.adapters import get_adapter
from utils import schema, validator

OUTPUT_DIR = os.path.join(HERE, "samples", "outputs")

mcp = FastMCP("formpilot")


@mcp.tool()
def list_templates() -> list:
    """列出所有可用表单模板（id / 名称 / 部门 / 格式）。"""
    return schema.list_templates()


def _export(tmpl: dict, fields: Any) -> str:
    """共用填表-导出管线：校验 + 派发到适配器。被 fill_form / create_custom_table 复用。"""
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


@mcp.tool()
def fill_form(template_id: str, fields: Any) -> str:
    """按预设模板填表并导出文件。

    Args:
        template_id: 模板 id（由 list_templates 获取）。
        fields: 已映射的结构化字段值。
                单行：dict（键 = 字段 key，由宿主 Agent 从自然语言映射得到）；
                多行（批量生成整张表）：list[dict]，每个元素一行记录。
    """
    tmpl = schema.load_template(template_id)
    if not tmpl:
        return f"错误：找不到模板 {template_id}（先用 list_templates 查看可用模板）"
    return _export(tmpl, fields)


@mcp.tool()
def create_custom_table(
    table_json: dict,
    fields: Any,
    base_template_id: str | None = None,
) -> str:
    """当预设模板无法覆盖表单内容时，由模型用 JSON 自定义定义或基于预设修改表格并导出。

    适用场景：表格结构特殊、预设模板里没有对应字段，或需要临时加列/改列。

    Args:
        table_json: 自定义表格定义，与 templates/*.json 同结构。常用键：
            - name: 表名（必填，用于文件名与表头）
            - fields: List[dict]，每列定义：
                {key, label, type(默认 string), required, default, min, computed}
              type ∈ {string, text, integer, number, boolean, date}
              computed: 派生列，如 "wins*3+draws"（仅允许字段参与算术）
            - adapter: 导出格式，默认 'excel'（其余格式待团队实现）
            - output_filename: 可选，支持 {{key}} 占位符；缺省按 name 生成
            - department / description: 可选，仅用于说明
        fields: 数据，与 fill_form 一致：
                单行 dict 或多行 list[dict]（每行一条记录）。
        base_template_id: 可选。先加载该预设模板，再用 table_json 的同名键覆盖合并，
            实现「在预设基础上自定义修改」。例如只改字段、其余沿用预设。
    """
    if not isinstance(table_json, dict):
        return "错误：table_json 需为对象(dict)"
    base = schema.load_template(base_template_id) if base_template_id else {}
    if base_template_id and not base:
        return f"错误：找不到基础模板 {base_template_id}"
    # 合并：base 的键被 table_json 覆盖（自定义修改）
    tmpl = dict(base)
    for k, v in table_json.items():
        tmpl[k] = v
    if not tmpl.get("fields"):
        return "错误：自定义表格必须包含 fields 字段定义（列定义）"

    tmpl.setdefault("id", "custom")
    tmpl.setdefault("name", "自定义表格")
    tmpl.setdefault("adapter", base.get("adapter", "excel"))
    return _export(tmpl, fields)


def _locate_existing(tmpl: dict, file_path: str | None) -> str | None:
    """定位已存在的目标 Excel 文件。

    - 显式 file_path：存在即返回，否则 None。
    - 省略：按模板 output_filename 的静态前缀/后缀在 OUTPUT_DIR 自动查找最新匹配文件。
    """
    if file_path:
        return file_path if os.path.exists(file_path) else None
    pattern = tmpl.get("output_filename", "")
    if not pattern:
        return None
    prefix = pattern.split("{{", 1)[0]
    suffix = pattern.rsplit("}}", 1)[-1] if "}}" in pattern else ""
    matches = _glob.glob(os.path.join(OUTPUT_DIR, prefix + "*" + suffix))
    if not matches:
        return None
    matches.sort(key=os.path.getmtime, reverse=True)
    return matches[0]


@mcp.tool()
def append_rows(
    template_id: str,
    fields: Any,
    file_path: str | None = None,
) -> str:
    """向已存在的 Excel 文件追加新行（事后补录，不重新生成、保留原有数据）。

    与 fill_form 的区别：fill_form 生成一份全新文件；append_rows 在既有文件末尾
    追加记录，适用于「表已填好、事后要补几条」的场景。

    Args:
        template_id: 模板 id（决定校验规则与列顺序，需与生成该文件的模板一致）。
        fields: 追加的数据，单行 dict 或多行 list[dict]（每行一条记录）。
        file_path: 可选。目标 xlsx 完整路径；省略时按模板 output_filename
            自动定位 OUTPUT_DIR 下最新匹配的文件。
    """
    tmpl = schema.load_template(template_id)
    if not tmpl:
        return f"错误：找不到模板 {template_id}（先用 list_templates 查看可用模板）"
    if tmpl.get("adapter", "excel") != "excel":
        return (
            f"错误：append_rows 当前仅支持 excel 适配器"
            f"（模板 adapter={tmpl.get('adapter')}）"
        )
    target = _locate_existing(tmpl, file_path)
    if not target:
        return (
            "错误：找不到目标 Excel 文件（可用 file_path 显式指定，"
            "或先用 fill_form 生成）"
        )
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
        wb = load_workbook(target)
        ws = wb.active
        fields_def = tmpl.get("fields", [])
        for row in rows_valid:
            ws.append([row.get(f["key"]) for f in fields_def])
        wb.save(target)
    except Exception as e:  # noqa: BLE001
        return f"追加失败：{e}"
    return f"已追加 {len(rows_valid)} 行到：{target}（原文件已更新）"


if __name__ == "__main__":
    mcp.run()
