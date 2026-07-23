"""问卷星适配器。【待实现】

MVP 不直连 API（收费 / 需申请），改为产出可批量导入的题目文本 / Excel 模板。
后续获 API Key 再升级为实时 JSON 推送（见技术框架分析 §4.6）。
"""
from __future__ import annotations

from .base import Adapter, register


class WenjuanAdapter(Adapter):
    format = "wenjuan"

    def export(self, template: dict, values: dict, output_dir: str) -> str:
        raise NotImplementedError(
            "问卷星适配器待实现：生成可批量导入的题目模板（API 收费需申请）"
        )


register("wenjuan", WenjuanAdapter)
