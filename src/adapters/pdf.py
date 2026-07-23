"""PDF 适配器（reportlab）。【待实现】"""
from __future__ import annotations

from .base import Adapter, register


class PdfAdapter(Adapter):
    format = "pdf"

    def export(self, template: dict, values: dict, output_dir: str) -> str:
        raise NotImplementedError("PDF 适配器待实现：用 reportlab 生成带表格 PDF")


register("pdf", PdfAdapter)
