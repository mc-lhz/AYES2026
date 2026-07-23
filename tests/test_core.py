"""FormPilot 冒烟测试：加载 → 校验（含计算字段） → 导出 xlsx → 读回验证。

覆盖单条与多行（批量生成整张表）两条路径。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from utils.adapters import get_adapter
from utils import schema, validator


def test_flow() -> str:
    # 1) 列表能加载到样例模板
    templates = schema.list_templates()
    assert any(t["id"] == "tiyu_saicheng" for t in templates), "模板未加载"

    # 2) 加载 + 校验（含计算字段 points = wins*3 + draws*1）
    tmpl = schema.load_template("tiyu_saicheng")
    ok, values, errors = validator.validate(
        tmpl, {"class_name": "高一(3)班", "wins": 5, "draws": 2, "losses": 1}
    )
    assert ok, errors
    assert values["points"] == 17, values  # 5*3 + 2*1

    # 3) 导出（单条包成 list 以统一接口）
    adapter = get_adapter(tmpl["adapter"])
    out = os.path.join(ROOT, "samples", "outputs")
    path = adapter.export(tmpl, [values], out)
    assert os.path.exists(path), path

    # 4) 读回验证
    from openpyxl import load_workbook

    wb = load_workbook(path)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    assert ws.cell(row=1, column=1).value, "缺少标题行"
    assert rows[2][0] == "高一(3)班", rows  # 标题+表头之后才是数据
    return path


def test_multiline() -> str:
    """多行（批量生成整张表）端到端验证。"""
    tmpl = schema.load_template("tiyu_saicheng")
    rows = [
        {"class_name": "高一(1)班", "wins": 5, "draws": 2, "losses": 1},
        {"class_name": "高一(2)班", "wins": 3, "draws": 3, "losses": 2},
        {"class_name": "高一(3)班", "wins": 4, "draws": 1, "losses": 3},
    ]
    ok, vals, errors = validator.validate_rows(tmpl, rows)
    assert ok, errors
    assert vals[0]["points"] == 17 and vals[2]["points"] == 13, vals  # 4*3+1=13

    adapter = get_adapter(tmpl["adapter"])
    out = os.path.join(ROOT, "samples", "outputs")
    path = adapter.export(tmpl, vals, out)
    assert os.path.exists(path), path

    from openpyxl import load_workbook

    wb = load_workbook(path)
    sheet_rows = list(wb.active.iter_rows(values_only=True))
    assert len(sheet_rows) == 5, sheet_rows  # 标题 + 表头 + 3 数据
    assert sheet_rows[2][0] == "高一(1)班" and sheet_rows[4][0] == "高一(3)班", sheet_rows
    return path


def test_custom_table() -> str:
    """自定义表格接口：模型用 JSON 直接定义表格并批量导出，无需预设模板。"""
    # 自定义列定义（模拟模型从自然语言归纳出的表格结构）
    table_json = {
        "name": "社团招新明细",
        "adapter": "excel",
        "output_filename": "招新_{{club}}",
        "fields": [
            {"key": "club", "label": "社团", "type": "string", "required": True},
            {"key": "name", "label": "姓名", "type": "string", "required": True},
            {"key": "grade", "label": "年级", "type": "integer", "min": 1},
            {"key": "fee", "label": "会费", "type": "number", "default": 0},
            {"key": "headcount", "label": "人数", "type": "integer", "computed": "grade+0"},
        ],
    }
    rows = [
        {"club": "模联", "name": "张三", "grade": 10},
        {"club": "街舞", "name": "李四", "grade": 11, "fee": 50},
    ]
    adapter = get_adapter(table_json["adapter"])
    ok, vals, errors = validator.validate_rows(table_json, rows)
    assert ok, errors
    out = os.path.join(ROOT, "samples", "outputs")
    path = adapter.export(table_json, vals, out)
    assert os.path.exists(path), path
    from openpyxl import load_workbook

    wb = load_workbook(path)
    sheet_rows = list(wb.active.iter_rows(values_only=True))
    assert sheet_rows[1] == ("社团", "姓名", "年级", "会费", "人数"), sheet_rows
    assert sheet_rows[2][0] == "模联" and sheet_rows[3][0] == "街舞", sheet_rows
    return path


def test_custom_table_from_base() -> str:
    """基于预设模板自定义修改：继承 tiyu_saicheng，追加一列「备注」。"""
    table_json = {
        "fields": [
            {"key": "class_name", "label": "班级", "type": "string", "required": True},
            {"key": "wins", "label": "胜", "type": "integer", "default": 0},
            {"key": "draws", "label": "平", "type": "integer", "default": 0},
            {"key": "losses", "label": "负", "type": "integer", "default": 0},
            {"key": "points", "label": "积分", "type": "integer", "computed": "wins*3+draws"},
            {"key": "note", "label": "备注", "type": "string"},  # 自定义追加列
        ]
    }
    rows = [{"class_name": "高一(9)班", "wins": 2, "draws": 1, "note": "新晋黑马"}]
    # 复用 server._export 的合并逻辑（base + override）
    import server as srv

    result = srv.create_custom_table(table_json, rows, base_template_id="tiyu_saicheng")
    assert result.startswith("已生成文件："), result
    from openpyxl import load_workbook

    path = result[len("已生成文件：") :].split("（")[0]
    wb = load_workbook(path)
    sheet_rows = list(wb.active.iter_rows(values_only=True))
    assert sheet_rows[1][-1] == "备注", sheet_rows
    assert sheet_rows[2][-1] == "新晋黑马", sheet_rows
    return path


def test_styled_export() -> str:
    """样式与真实类型：标题行 / 表头填充 / 日期为 datetime / 整数格式 0。"""
    import datetime as _dt

    tmpl = schema.load_template("jiji_discipline")
    row = {"class_name": "高一(3)班", "date": "2026-07-24", "reason": "眼保健操未做", "deduct": 2}
    ok, vals, errors = validator.validate_rows(tmpl, [row])
    assert ok, errors
    adapter = get_adapter(tmpl["adapter"])
    out = os.path.join(ROOT, "samples", "outputs")
    path = adapter.export(tmpl, vals, out)

    from openpyxl import load_workbook

    wb = load_workbook(path)
    ws = wb.active
    assert ws.cell(row=1, column=1).value == tmpl["name"], "标题行缺失"
    hfill = ws.cell(row=2, column=1).fill
    assert hfill and hfill.fgColor and hfill.fgColor.rgb not in (None, "00000000"), "表头未填充"
    date_col = next(i for i, f in enumerate(tmpl["fields"], 1) if f["key"] == "date")
    dval = ws.cell(row=3, column=date_col).value
    assert isinstance(dval, _dt.date), f"日期未写成真实日期: {dval!r}"
    assert ws.cell(row=3, column=date_col).number_format == "yyyy-mm-dd", "日期格式缺失"
    deduct_col = next(i for i, f in enumerate(tmpl["fields"], 1) if f["key"] == "deduct")
    assert ws.cell(row=3, column=deduct_col).number_format == "0", "整数格式缺失"
    return path


if __name__ == "__main__":
    p1 = test_flow()
    p2 = test_multiline()
    p3 = test_custom_table()
    p4 = test_custom_table_from_base()
    p5 = test_styled_export()
    print("PASS single:", p1)
    print("PASS multiline:", p2)
    print("PASS custom_table:", p3)
    print("PASS custom_from_base:", p4)
    print("PASS styled_export:", p5)
