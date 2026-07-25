"""MCP 调用演示：用标准 mcp 客户端经 stdio 拉起 server.py 并调用工具。

证明 FormPilot 核心（无 UI）可直接被任意 MCP 宿主（TRAE/Cursor/Claude/本脚本）驱动。
注意：FastMCP 把 list 返回值拆成「每个元素一个 text 块」，故需聚合后再 json.loads。
运行：<venv>/python.exe mcp_demo.py
"""
import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "server.py")
VENV_PY = r"C:\Users\admin\.workbuddy\binaries\python\envs\default\Scripts\python.exe"


def data_of(result):
    """聚合 MCP 返回：单块直接解析 JSON，多块（list 被拆块）逐个解析后拼成列表。"""
    texts = [c.text for c in result.content if getattr(c, "type", None) == "text" and getattr(c, "text", None)]
    if len(texts) == 1:
        try:
            return json.loads(texts[0])
        except Exception:
            return texts[0]
    parsed, ok = [], True
    for t in texts:
        try:
            parsed.append(json.loads(t))
        except Exception:
            ok = False
            break
    return parsed if ok else "\n".join(texts)


def text_of(result) -> str:
    return data_of(result) if isinstance(data_of(result), str) else json.dumps(data_of(result), ensure_ascii=False)


async def main():
    params = StdioServerParameters(command=VENV_PY, args=[SERVER], cwd=HERE)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            print("== MCP 会话已建立（stdio）==")

            # 1) list_templates
            tpls = data_of(await session.call_tool("list_templates", {}))
            print(f"\n[list_templates] 共 {len(tpls)} 个模板：")
            for t in tpls:
                print(f"  - {t['id']:<20} {t['name']} ({t.get('adapter')})")

            # 2) get_template（kaoqin）展示 schema
            tmpl = data_of(await session.call_tool("get_template", {"template_id": "kaoqin"}))
            print(f"\n[get_template=kaoqin] 字段定义：")
            for f in tmpl["fields"]:
                print(f"  - {f['key']:<12} {f['label']} ({f['type']})")

            # 3) fill_form 多行 -> Excel
            rows = [
                {"name": "张三", "class_name": "高一(3)班", "late": 1, "early": 0, "leave_days": 2},
                {"name": "李四", "class_name": "高一(3)班", "late": 0, "early": 1, "leave_days": 0},
            ]
            print(f"\n[fill_form=kaoqin] {data_of(await session.call_tool('fill_form', {'template_id': 'kaoqin', 'fields': rows}))}")

            # 4) fill_form 单条 -> Word
            doc = {
                "activity": "迎新晚会", "dept": "文艺部", "applicant": "王五",
                "phone": "13800000000", "date": "2026-09-01", "count": 200,
                "budget": 5000.0, "content": "新生欢迎晚会", "approver": "赵六",
            }
            print(f"\n[fill_form=huodong_approval] {data_of(await session.call_tool('fill_form', {'template_id': 'huodong_approval', 'fields': doc}))}")

            # 5) append_rows 追加一行到刚才的 Excel
            print(f"\n[append_rows=kaoqin] {data_of(await session.call_tool('append_rows', {'template_id': 'kaoqin', 'fields': {'name': '王二', 'class_name': '高一(3)班', 'late': 0, 'early': 0, 'leave_days': 1}}))}")


if __name__ == "__main__":
    asyncio.run(main())
