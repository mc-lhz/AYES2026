"""根据中招志愿者排班表，经 MCP 调用 fill_form 生成「志愿时长记录」。

- 解析排班表各 Sheet 抽出志愿者（班级+姓名+任务）
- 时长规则：整理工作类（含 整理/装袋/材料）= 2 小时；其他 = 3 小时
- 通过标准 MCP 客户端（stdio）拉起 server.py，调用 fill_form('volunteer_hours', rows)
"""
import asyncio
import json
import os
import re

import openpyxl
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "server.py")
VENV_PY = r"C:\Users\admin\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
SRC = r"C:\Users\admin\WorkBuddy\AYES\testxlsx\2026中招志愿者排班表【2026.7.11台风应对版】.xlsx"


def split_name(s: str):
    """从『姓名[电话]』或『高三4班黄天祎』中拆出 (班级, 姓名)。"""
    s = str(s).replace("\n", "").strip()
    s = re.sub(r"1[3-9]\d{9}", "", s)  # 去手机号
    m = re.match(r"^(高一|高二|高三|初一|初二|初三)([0-9]+班)", s)
    if m:
        return m.group(0), s[m.end():].strip()
    return "", s


def classify_hours(activity: str) -> int:
    a = activity or ""
    if any(k in a for k in ("整理", "装袋", "材料")):
        return 2
    return 3


def parse():
    wb = openpyxl.load_workbook(SRC, data_only=True)
    rows = []
    for ws in wb.worksheets:
        title = str(ws.title)
        if "嘉年华" in title or "大本营" in title:
            # 列：1负责老师 2服务任务 3服务学校 4集合地点 5组长 6-11组员 12备注
            for r in range(3, ws.max_row + 1):
                task = ws.cell(r, 2).value
                if not task:
                    continue
                activity = str(task).strip()
                school = ws.cell(r, 3).value
                hours = classify_hours(activity)
                for c in range(5, 12):  # 组长 + 组员×6
                    v = ws.cell(r, c).value
                    if not v:
                        continue
                    cls, name = split_name(v)
                    if not name:
                        continue
                    rows.append({
                        "activity": activity,
                        "hours": hours,
                        "class_name": cls or (str(school) if school else ""),
                        "name": name,
                        "note": str(school) if school else "",
                    })
        else:
            # 正大门时段排班：找表头行（首格=班级），其上为时段行
            hdr = None
            for r in range(1, ws.max_row + 1):
                if ws.cell(r, 1).value == "班级":
                    hdr = r
                    break
            if not hdr:
                continue
            m = re.search(r"(\d+\.\d+)", str(ws.cell(1, 1).value))
            activity = "正大门值守" + (f"({m.group(1)})" if m else "")
            hours = classify_hours(activity)  # 值守=其他=3h
            for r in range(hdr + 1, ws.max_row + 1):
                for c in range(1, ws.max_column, 2):
                    cls = ws.cell(r, c).value
                    nm = ws.cell(r, c + 1).value
                    if cls is None and nm is None:
                        continue
                    name = split_name(nm)[1] if nm else ""
                    class_name = str(cls).strip() if cls is not None else ""
                    if name:
                        rows.append({
                            "activity": activity,
                            "hours": hours,
                            "class_name": class_name,
                            "name": name,
                            "note": "",
                        })
    return rows


def data_of(result):
    texts = [c.text for c in result.content
             if getattr(c, "type", None) == "text" and getattr(c, "text", None)]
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


async def main():
    rows = parse()
    acts = {}
    for x in rows:
        acts[x["activity"]] = acts.get(x["activity"], 0) + 1
    print(f"解析出志愿者记录 {len(rows)} 条；活动分布：")
    for a, n in acts.items():
        print(f"  - {a}: {n} 条（{classify_hours(a)}h/人）")
    print("样例前 5 条：")
    for x in rows[:5]:
        print("   ", x)

    params = StdioServerParameters(command=VENV_PY, args=[SERVER], cwd=HERE)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            res = data_of(await session.call_tool(
                "fill_form", {"template_id": "volunteer_hours", "fields": rows}))
            print("\n[MCP fill_form=volunteer_hours]")
            print(res)


if __name__ == "__main__":
    asyncio.run(main())
