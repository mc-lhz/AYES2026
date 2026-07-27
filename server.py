"""FormPilot MCP Server 入口（FastMCP）。

宿主（TRAE / Cursor / Claude …）加载本文件即获得以下工具：
  - list_templates():        列出可用表单模板
  - get_template(id):        读取某模板完整定义（字段 key/类型/必填），供调用前确认
  - fill_form(...):          按预设模板填表并导出（生成新文件，带标题/表头样式/冻结/筛选）
  - create_custom_table(...):当内容不符合任何预设时，模型用 JSON 自定义/修改表格并导出
  - append_rows(...):        向已存在的 Excel 文件追加新行（按表头定位列，事后补录）
  - suggest_template(...):   自然语言描述需求 → BM25 推荐最相关模板（RAG-lite）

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
from utils.adapters import get_adapter, excel_value, number_format_for
from utils import schema, validator, retrievers
import json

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


def _find_header(ws, fields_def: list) -> tuple:
    """在文件前 20 行内定位表头行，返回 (row, {field_key: col_index})。

    通过表头单元格值匹配字段 label 或 key（兼容「有标题行 / 无标题行」两种情况）。
    找不到返回 (None, None)。
    """
    labels = {f.get("label", f["key"]) for f in fields_def}
    for r in range(1, min(ws.max_row, 20) + 1):
        header_cells = {
            c: ws.cell(row=r, column=c).value
            for c in range(1, ws.max_column + 1)
        }
        matched = 0
        for v in header_cells.values():
            if v in labels:
                matched += 1
            elif isinstance(v, str) and v in {f["key"] for f in fields_def}:
                matched += 1
        if matched >= max(1, len(fields_def) - 1):
            col_map: dict = {}
            for f in fields_def:
                target = f.get("label", f["key"])
                for c, v in header_cells.items():
                    if v == target or v == f["key"]:
                        col_map[f["key"]] = c
                        break
            return r, col_map
    return None, None


@mcp.tool()
def append_rows(
    template_id: str,
    fields: Any,
    file_path: str | None = None,
) -> str:
    """向已存在的 Excel 文件追加新行（事后补录，不重新生成、保留原有数据）。

    与 fill_form 的区别：fill_form 生成一份全新文件；append_rows 在既有文件末尾
    追加记录，适用于「表已填好、事后要补几条」的场景。

    健壮性：按表头 label/key 定位目标列（不依赖列顺序）；自动跳过末尾空行/汇总行，
    定位真正的最后数据行；若文件表头与模板字段不匹配则直接报错，不会静默写错列。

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
        from openpyxl.styles import Alignment, Border, Font, Side
        from openpyxl.utils import get_column_letter

        THIN = Side(style="thin", color="D9D9D9")
        BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
        CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
        LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

        wb = load_workbook(target)
        ws = wb.active
        fields_def = tmpl.get("fields", [])

        # 1) 定位表头（兼容有/无标题行）；并核对列是否齐全
        header_row, col_map = _find_header(ws, fields_def)
        if header_row is None:
            return (
                "错误：目标文件表头与模板不匹配，无法安全追加"
                f"（模板字段：{', '.join(f['key'] for f in fields_def)}）"
            )
        missing = [f["key"] for f in fields_def if f["key"] not in col_map]
        if missing:
            return "错误：目标文件缺少以下列，无法安全追加：" + ", ".join(missing)

        # 2) 定位真正的最后数据行（跳过末尾空行/汇总行）
        last = header_row
        for r in range(header_row + 1, ws.max_row + 1):
            if any(
                ws.cell(row=r, column=col).value not in (None, "")
                for col in col_map.values()
            ):
                last = r
        start = last + 1

        # 3) 按列映射写入，并套用与数据行一致的类型格式 / 边框
        for offset, row in enumerate(rows_valid, start=start):
            r = offset
            for f in fields_def:
                col = col_map[f["key"]]
                cell = ws.cell(
                    row=r, column=col, value=excel_value(f, row.get(f["key"]))
                )
                cell.border = BORDER
                cell.font = Font(size=11)
                cell.alignment = (
                    LEFT if f.get("type", "string") in ("string", "text") else CENTER
                )
                nf = number_format_for(f.get("type", "string"))
                if nf:
                    cell.number_format = nf
        wb.save(target)
    except Exception as e:  # noqa: BLE001
        return f"追加失败：{e}"
    return f"已追加 {len(rows_valid)} 行到：{target}（原文件已更新）"


@mcp.tool()
def suggest_template(need: str, top_k: int = 3) -> list:
    """用户用自然语言描述需求，自动推荐最相关的表单模板（RAG-lite / BM25 关键词检索）。

    对模板元数据（名称 / 部门 / 描述 / 字段名）做 BM25 打分排序：零依赖、零 token 成本、
    纯本地运行，契合 local-first 隐私合规。推荐结果交由宿主 Agent 与用户确认后，
    再调用 fill_form / create_custom_table 落表。

    Args:
        need: 自然语言需求，如「我要做个中招志愿者排班表」「统计一下志愿时长」。
        top_k: 返回模板数量上限，默认 3。
    Returns:
        相关模板精简清单（id / name / department / description），按相关度降序。
    """
    full = [t for t in (schema.load_template(t["id"]) for t in schema.list_templates()) if t]
    ranked = retrievers.suggest(need, full, top_k=top_k)
    return [
        {
            "id": t.get("id"),
            "name": t.get("name"),
            "department": t.get("department"),
            "description": t.get("description", ""),
        }
        for t in ranked
    ]


@mcp.tool()
def get_template(template_id: str) -> dict:
    """读取某模板的完整定义，供调用前确认字段 key / 类型 / 必填 / 默认值。

    宿主 Agent 在 fill_form / append_rows 之前调用本工具，可避免「盲猜字段 key」
    而退化为 create_custom_table 另存新文件。

    Args:
        template_id: 模板 id（由 list_templates 获取）。
    Returns:
        模板字典（含 id / name / fields 等）；找不到返回带 error 键的字典。
    """
    tmpl = schema.load_template(template_id)
    if not tmpl:
        return {"error": f"找不到模板 {template_id}（先用 list_templates 查看）"}
    return tmpl


if __name__ == "__main__":
    mcp.run()
