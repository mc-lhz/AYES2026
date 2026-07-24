"""导出适配器与注册表（合并自原 src/adapters/*）。

每个导出格式一个适配器（Excel / Word / PDF / 在线 / 问卷星）。
新增适配器：继承 Adapter，实现 export()，并在本文件底部 register()。

注意：openpyxl 与 python-docx 均为已装依赖，故在模块级预导入（同时规避 stdio
事件循环内惰性 import 卡死）；PDF 依赖（reportlab）尚未引入，其适配器保持 stub。
"""
from __future__ import annotations

import datetime as _dt
import os
import re
from typing import Any

import openpyxl  # 已装依赖，模块级预导入
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import docx  # 已装依赖（python-docx），模块级预导入，避免 stdio 事件循环内惰性 import 卡死
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt

# ---- 样式常量（学生会报表观感） ----
HEADER_FILL = PatternFill("solid", fgColor="185FA5")
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
TITLE_FONT = Font(bold=True, size=14, color="0C447C")
BODY_FONT = Font(size=11)
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)

_DATE_FMT = "yyyy-mm-dd"


class Adapter:
    format: str = ""  # 如 'xlsx'

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        raise NotImplementedError

    def render_filename(self, template: dict, rows: list) -> str:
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


# ---------------------------------------------------------------------------
# 注册表（新增适配器在文件底部 register() 即可）
# ---------------------------------------------------------------------------
registry: dict[str, type[Adapter]] = {}


def register(name: str, cls: type[Adapter]) -> None:
    registry[name] = cls


def get_adapter(name: str) -> Adapter:
    if name not in registry:
        avail = ", ".join(sorted(registry)) or "(无)"
        raise KeyError(f"未注册适配器：{name}（可用：{avail}）")
    return registry[name]()


# ---------------------------------------------------------------------------
# 单元格取值 / 格式（被 export 与 append 共用）
# ---------------------------------------------------------------------------
def excel_value(field: dict, raw: Any) -> Any:
    """把校验后的值转成 Excel 真正识别的类型（日期→datetime.date 等）。"""
    ftype = field.get("type", "string")
    if raw is None:
        return None
    if ftype == "date":
        if isinstance(raw, _dt.datetime):
            return raw.date()
        if isinstance(raw, _dt.date):
            return raw
        return raw  # 校验层已是 date；兜底原值
    return raw


def number_format_for(ftype: str) -> str | None:
    return {"integer": "0", "number": "0.00", "date": _DATE_FMT}.get(ftype)


def _set_eastasia(rpr, font: str) -> None:
    """给 run/style 的 rPr 设置 w:eastAsia，使中文用指定字体渲染。"""
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), font)


def _docx_value(field: dict, raw: Any) -> str:
    """转成 Word 单元格里展示的文本（日期→YYYY-MM-DD，布尔→是/否，空→''）。"""
    if raw is None:
        return ""
    val = excel_value(field, raw)
    ftype = field.get("type", "string")
    if ftype == "boolean":
        return "是" if val else "否"
    if ftype == "date" and hasattr(val, "strftime"):
        return val.strftime("%Y-%m-%d")
    return str(val)


def _cjk_width(s: str) -> int:
    """估算显示宽度：CJK 字符算 2，其余算 1。"""
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in str(s))


# ---------------------------------------------------------------------------
# Excel 适配器：带标题 / 表头样式 / 冻结 / 筛选 / 类型格式 / 合计 / 校验
# ---------------------------------------------------------------------------
class ExcelAdapter(Adapter):
    format = "xlsx"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        os.makedirs(output_dir, exist_ok=True)
        fields = template.get("fields", [])
        ncols = max(len(fields), 1)

        wb = Workbook()
        ws = wb.active
        ws.title = (template.get("name") or "表单")[:31]

        # 1) 标题行（合并、加粗、居中）
        ws.append([template.get("name") or "表单"])
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=ncols)
        tcell = ws.cell(row=1, column=1)
        tcell.font = TITLE_FONT
        tcell.alignment = CENTER

        # 2) 表头行（填充 + 白字 + 居中 + 边框）
        hdr_row = 2
        ws.append([f.get("label", f["key"]) for f in fields])
        for c in range(1, ncols + 1):
            cell = ws.cell(row=hdr_row, column=c)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = CENTER
            cell.border = BORDER

        # 3) 数据行（按类型写真实值 + 格式 + 对齐 + 边框）
        data_last = hdr_row
        for ri, row in enumerate(rows, start=hdr_row + 1):
            ws.append([excel_value(f, row.get(f["key"])) for f in fields])
            for c, f in enumerate(fields, start=1):
                cell = ws.cell(row=ri, column=c)
                cell.font = BODY_FONT
                cell.alignment = LEFT if f.get("type", "string") in ("string", "text") else CENTER
                nf = number_format_for(f.get("type", "string"))
                if nf:
                    cell.number_format = nf
                cell.border = BORDER
            data_last = ri

        # 4) 合计行（可选：template["summary"] = {"key","op":"sum","label"}）
        summary = template.get("summary")
        if summary and summary.get("op", "sum") == "sum" and summary.get("key"):
            key = summary["key"]
            label = summary.get("label", "合计")
            total = sum(
                (r.get(key) or 0) for r in rows if isinstance(r.get(key), (int, float))
            )
            srow = data_last + 1
            for c in range(1, ncols + 1):
                ws.cell(row=srow, column=c).border = BORDER
            ws.cell(row=srow, column=1, value=label).font = Font(bold=True)
            for i, f in enumerate(fields, start=1):
                if f["key"] == key:
                    sc = ws.cell(row=srow, column=i, value=total)
                    sc.font = Font(bold=True)
                    nf = number_format_for(f.get("type", "string"))
                    if nf:
                        sc.number_format = nf
                    break

        # 5) 中文感知自动列宽
        for c in range(1, ncols + 1):
            maxw = 0
            for r in range(1, data_last + 1):
                v = ws.cell(row=r, column=c).value
                if v is not None:
                    maxw = max(maxw, _cjk_width(str(v)))
            ws.column_dimensions[get_column_letter(c)].width = min(max(maxw + 2, 9), 40)

        # 6) 冻结（标题+表头）与自动筛选
        ws.freeze_panes = "A3"
        if fields:
            last_col = get_column_letter(ncols)
            ws.auto_filter.ref = f"A{hdr_row}:{last_col}{data_last}"

        # 7) 数据校验（下拉 options / 整数范围 min~max）
        for i, f in enumerate(fields, start=1):
            opts = f.get("options")
            if opts:
                dv = DataValidation(
                    type="list",
                    formula1='"' + ",".join(str(o) for o in opts) + '"',
                    allow_blank=True,
                )
                ws.add_data_validation(dv)
                dv.add(f"{get_column_letter(i)}{hdr_row + 1}:{get_column_letter(i)}{data_last}")
            elif f.get("type") == "integer" and ("min" in f or "max" in f):
                lo = f.get("min", -(10 ** 9))
                hi = f.get("max", 10 ** 9)
                dv = DataValidation(
                    type="whole",
                    operator="between",
                    formula1=str(lo),
                    formula2=str(hi),
                    allow_blank=True,
                )
                ws.add_data_validation(dv)
                dv.add(f"{get_column_letter(i)}{hdr_row + 1}:{get_column_letter(i)}{data_last}")

        filename = self.render_filename(template, rows)
        if not filename.endswith(".xlsx"):
            filename += ".xlsx"
        path = os.path.join(output_dir, filename)
        wb.save(path)
        return path


register("excel", ExcelAdapter)


class WordAdapter(Adapter):
    format = "docx"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        raise NotImplementedError(
            "Word 适配器待实现：用 python-docx 生成 .docx（审批单 / 通知回执）"
        )


class WordAdapter(Adapter):
    format = "docx"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        os.makedirs(output_dir, exist_ok=True)
        fields = template.get("fields", [])
        doc = Document()

        # 默认中文字体（宋体）；标题用黑体。python-docx 默认西文字体不渲染中文，
        # 必须同时设置 rFonts 的 w:eastAsia。
        normal = doc.styles["Normal"]
        normal.font.name = "宋体"
        normal.font.size = Pt(11)
        _set_eastasia(normal.element.get_or_add_rPr(), "宋体")

        # 标题（居中、加粗、黑体）
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(template.get("name") or "表单")
        run.bold = True
        run.font.size = Pt(16)
        _set_eastasia(run._element.get_or_add_rPr(), "黑体")

        if len(rows) <= 1:
            # 单条记录：行政审批单 / 回执样式（标签 | 值 两列）
            table = doc.add_table(rows=0, cols=2)
            table.style = "Table Grid"
            record = rows[0] if rows else {}
            for f in fields:
                cells = table.add_row().cells
                lr = cells[0].paragraphs[0].add_run(f.get("label", f["key"]))
                lr.bold = True
                _set_eastasia(lr._element.get_or_add_rPr(), "宋体")
                vr = cells[1].paragraphs[0].add_run(_docx_value(f, record.get(f["key"])))
                _set_eastasia(vr._element.get_or_add_rPr(), "宋体")
        else:
            # 多条记录：表头 + 数据行的标准表格（名单 / 批量回执）
            table = doc.add_table(rows=1, cols=max(len(fields), 1))
            table.style = "Table Grid"
            hdr = table.rows[0].cells
            for i, f in enumerate(fields):
                run = hdr[i].paragraphs[0].add_run(f.get("label", f["key"]))
                run.bold = True
                _set_eastasia(run._element.get_or_add_rPr(), "宋体")
            for record in rows:
                cells = table.add_row().cells
                for i, f in enumerate(fields):
                    run = cells[i].paragraphs[0].add_run(_docx_value(f, record.get(f["key"])))
                    _set_eastasia(run._element.get_or_add_rPr(), "宋体")

        filename = self.render_filename(template, rows)
        if not filename.endswith(".docx"):
            filename += ".docx"
        path = os.path.join(output_dir, filename)
        doc.save(path)
        return path


register("word", WordAdapter)


class PdfAdapter(Adapter):
    format = "pdf"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        raise NotImplementedError("PDF 适配器待实现：用 reportlab 生成带表格 PDF")


register("pdf", PdfAdapter)


class OnlineAdapter(Adapter):
    format = "online"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        raise NotImplementedError("在线表格适配器待实现：按平台 API / 导入格式推送")


register("online", OnlineAdapter)


class WenjuanAdapter(Adapter):
    format = "wenjuan"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        raise NotImplementedError(
            "问卷星适配器待实现：生成可批量导入的题目模板（API 收费需申请）"
        )


register("wenjuan", WenjuanAdapter)
