"""在线表格适配器。【待实现】对接对应平台导入 / API 格式。"""
from __future__ import annotations

from .base import Adapter, register


class OnlineAdapter(Adapter):
    format = "online"

    def export(self, template: dict, values: dict, output_dir: str) -> str:
        raise NotImplementedError("在线表格适配器待实现：按平台 API / 导入格式推送")


register("online", OnlineAdapter)
