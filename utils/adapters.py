"""导出适配器与注册表（合并自原 src/adapters/*）。

每个导出格式一个适配器（Excel / Word / PDF / 在线 / 问卷星）。
新增适配器：继承 Adapter，实现 export()，并在本文件底部 register()。

注意：仅 openpyxl 是当前已装依赖，故在模块级预导入（同时规避 stdio 事件循环内
惰性 import 卡死）；Word/PDF 依赖（python-docx / reportlab）尚未引入，其适配器
保持 stub，在 export() 内才尝试 import（或维持 NotImplementedError）。
"""
from __future__ import annotations

import os
import re
from typing import Any

import openpyxl  # 已装依赖，模块级预导入
from openpyxl import Workbook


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


registry: dict[str, type[Adapter]] = {}


def register(name: str, cls: type[Adapter]) -> None:
    registry[name] = cls


def get_adapter(name: str) -> Adapter:
    if name not in registry:
        avail = ", ".join(sorted(registry)) or "(无)"
        raise KeyError(f"未注册适配器：{name}（可用：{avail}）")
    return registry[name]()


class ExcelAdapter(Adapter):
    format = "xlsx"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        os.makedirs(output_dir, exist_ok=True)
        wb = Workbook()
        ws = wb.active
        ws.title = (template.get("name") or "表单")[:31]
        fields = template.get("fields", [])
        # 表头：标签
        ws.append([f.get("label", f["key"]) for f in fields])
        # 数据行：每行一条记录（支持多行批量生成整张表）
        for row in rows:
            ws.append([row.get(f["key"]) for f in fields])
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
