"""Excel 适配器（openpyxl）。首个已实现参考适配器。"""
from __future__ import annotations

import os
from typing import Any

from .base import Adapter, register


class ExcelAdapter(Adapter):
    format = "xlsx"

    def export(self, template: dict, rows: list, output_dir: str) -> str:
        from openpyxl import Workbook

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
