"""Word 适配器（python-docx）。【待实现】明天由认领人填充。"""
from __future__ import annotations

from .base import Adapter, register


class WordAdapter(Adapter):
    format = "docx"

    def export(self, template: dict, values: dict, output_dir: str) -> str:
        raise NotImplementedError(
            "Word 适配器待实现：用 python-docx 生成 .docx（审批单 / 通知回执）"
        )


register("word", WordAdapter)
