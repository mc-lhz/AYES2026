"""MCP 部署集成测试：直接调用 FastMCP 注册的工具处理器（call_tool），
等价于宿主 AI 工具经 MCP 派发时的真实执行路径，且不依赖子进程生命周期。

注：stdio 传输层也已手动验证——`python server.py` 能正确响应 initialize 握手。
    本测试聚焦"工具能否被宿主正确调用并返回预期结果"。

运行：python tests/test_mcp_server.py
要求：venv 内已装 mcp + openpyxl。
"""
import asyncio
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # formpilot/
sys.path.insert(0, HERE)

import server as srv  # 暴露 FastMCP 实例 srv.mcp 与工具


def _text(result) -> str:
    blocks = result.content if hasattr(result, "content") else result
    parts = [c.text for c in blocks if hasattr(c, "text") and c.text]
    if parts:
        return "".join(parts)
    for c in blocks:
        if isinstance(c, dict) and "result" in c:
            return c["result"]
    return ""


def _row_count(path: str) -> int:
    from openpyxl import load_workbook

    wb = load_workbook(path)
    return wb.active.max_row  # 含表头


async def main() -> None:
    mcp = srv.mcp

    # 1) 工具清单：四件套齐全
    tools = await mcp.list_tools()  # 返回 list[Tool]
    names = {t.name for t in tools}
    assert {
        "list_templates",
        "fill_form",
        "create_custom_table",
        "append_rows",
    } <= names, names
    print("PASS list_tools:", sorted(names))

    # 2) 列模板
    res = await mcp.call_tool("list_templates", {})
    text = _text(res)
    assert "tiyu_saicheng" in text and "kaoqin" in text, text
    print("PASS list_templates:", text[:50], "...")

    # 3) 预设模板填表（含计算字段）
    res = await mcp.call_tool(
        "fill_form",
        {
            "template_id": "tiyu_saicheng",
            "fields": {"class_name": "高一(3)班", "wins": 5, "draws": 2, "losses": 1},
        },
    )
    out = _text(res)
    assert out.startswith("已生成文件："), out
    print("PASS fill_form:", out)

    # 4) 自定义表格（模型用 JSON 定义，不依赖预设）
    res = await mcp.call_tool(
        "create_custom_table",
        {
            "table_json": {
                "name": "社团招新",
                "adapter": "excel",
                "output_filename": "招新_{{club}}",
                "fields": [
                    {"key": "club", "label": "社团", "type": "string", "required": True},
                    {"key": "name", "label": "姓名", "type": "string"},
                    {"key": "grade", "label": "年级", "type": "integer"},
                ],
            },
            "fields": [
                {"club": "模联", "name": "张三", "grade": 10},
                {"club": "街舞", "name": "李四", "grade": 11},
            ],
        },
    )
    out = _text(res)
    assert out.startswith("已生成文件："), out
    print("PASS create_custom_table:", out)

    # 5) 错误路径：未知模板应优雅提示，而非抛异常崩溃
    res = await mcp.call_tool("fill_form", {"template_id": "no_such", "fields": {}})
    out = _text(res)
    assert "找不到模板" in out, out
    print("PASS error_handling:", out)

    # 6) 追加新行：在已有 Excel 上追加，不重生成
    from src.adapters import get_adapter
    from src.core import schema as _schema

    tmpl = _schema.load_template("jiji_discipline")
    with tempfile.TemporaryDirectory() as td:
        seed = get_adapter("excel").export(
            tmpl,
            [{"class_name": "高一(3)班", "date": "2026-07-24", "reason": "眼保健操未做", "deduct": 2}],
            td,
        )
        before = _row_count(seed)
        res = await mcp.call_tool(
            "append_rows",
            {
                "template_id": "jiji_discipline",
                "fields": [
                    {"class_name": "高一(9)班", "date": "2026-07-24", "reason": "未佩戴校牌", "deduct": 1},
                    {"class_name": "高一(2)班", "date": "2026-07-24", "reason": "迟到", "deduct": 2},
                ],
                "file_path": seed,
            },
        )
        out = _text(res)
        after = _row_count(seed)
        assert out.startswith("已追加") and after == before + 2, out
        print("PASS append_rows:", out)

    print("\nALL MCP DEPLOY TESTS PASSED ✅")


if __name__ == "__main__":
    asyncio.run(main())
