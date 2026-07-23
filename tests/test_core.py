"""FormPilot 冒烟测试：加载 → 校验（含计算字段） → 导出 xlsx → 读回验证。

覆盖单条与多行（批量生成整张表）两条路径。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

from src.adapters import get_adapter
from src.core import schema, validator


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
    rows = list(wb.active.iter_rows(values_only=True))
    assert rows[1][0] == "高一(3)班", rows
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
    assert len(sheet_rows) == 4, sheet_rows  # 1 表头 + 3 数据
    assert sheet_rows[1][0] == "高一(1)班" and sheet_rows[3][0] == "高一(3)班", sheet_rows
    return path


if __name__ == "__main__":
    p1 = test_flow()
    p2 = test_multiline()
    print("PASS single:", p1)
    print("PASS multiline:", p2)
