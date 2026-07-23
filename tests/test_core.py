"""FormPilot 冒烟测试：加载 → 校验（含计算字段） → 导出 xlsx → 读回验证。"""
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

    # 3) 导出
    adapter = get_adapter(tmpl["adapter"])
    out = os.path.join(ROOT, "samples", "outputs")
    path = adapter.export(tmpl, values, out)
    assert os.path.exists(path), path

    # 4) 读回验证
    from openpyxl import load_workbook

    wb = load_workbook(path)
    rows = list(wb.active.iter_rows(values_only=True))
    assert rows[1][0] == "高一(3)班", rows
    return path


if __name__ == "__main__":
    p = test_flow()
    print("PASS:", p)
