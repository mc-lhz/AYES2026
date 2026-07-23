"""字段校验层。类型 / 必填 / 默认值 / 最小值 / 计算字段。

支持两种入口：
  - validate(template, fields)       单条（返回 (ok, dict, errors)）
  - validate_rows(template, rows)    多行（返回 (ok, list[dict], errors)，错误带行号）
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Tuple


def _coerce(value: Any, ftype: str) -> Any:
    if ftype == "integer":
        if isinstance(value, bool):
            raise ValueError("需要整数")
        return int(value)
    if ftype == "number":
        return float(value)
    if ftype == "boolean":
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "是", "y")
        return bool(value)
    if ftype == "date":
        # 解析为真正的 datetime.date，使 Excel 里是日期（可排序/筛选/透视），
        # 而非纯文本。支持常见写法：2026-07-24 / 2026/07/24 / 2026年07月24日。
        if isinstance(value, _dt.datetime):
            return value.date()
        if isinstance(value, _dt.date):
            return value
        if isinstance(value, str):
            s = value.strip()
            for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y年%m月%d日", "%m-%d", "%m/%d"):
                try:
                    return _dt.datetime.strptime(s, fmt).date()
                except ValueError:
                    continue
            raise ValueError(f"日期无法解析（应为 YYYY-MM-DD）：{value!r}")
        raise ValueError(f"日期类型不支持：{value!r}")
    # string / text / 未知类型：保持字符串
    return str(value)


def _compute(expr: str, values: dict) -> Any:
    # 仅允许字段值参与简单算术；禁用内置函数，防止注入
    return eval(expr, {"__builtins__": {}}, dict(values))


def _validate_row(template: dict, fields: dict) -> Tuple[bool, dict, list[str]]:
    """校验并归一化单行字段，返回 (ok, values, errors)。"""
    errors: list[str] = []
    values: dict = {}
    for f in template.get("fields", []):
        key = f["key"]
        ftype = f.get("type", "string")
        required = f.get("required", False)
        if "computed" in f:
            continue  # 计算字段最后统一处理
        present = key in fields and fields[key] not in (None, "")
        if present:
            try:
                values[key] = _coerce(fields[key], ftype)
            except (ValueError, TypeError) as e:
                errors.append(f"字段「{f.get('label', key)}」类型错误：{e}")
                continue
            if "min" in f and isinstance(values[key], (int, float)):
                if values[key] < f["min"]:
                    errors.append(f"字段「{f.get('label', key)}」小于最小值 {f['min']}")
        elif required:
            errors.append(f"缺少必填字段「{f.get('label', key)}」")
        elif "default" in f:
            values[key] = _coerce(f["default"], ftype)
        else:
            values[key] = None
    # 计算字段
    for f in template.get("fields", []):
        if "computed" in f:
            try:
                values[f["key"]] = _compute(f["computed"], values)
            except Exception as e:  # noqa: BLE001
                errors.append(f"计算字段「{f.get('label', f['key'])}」失败：{e}")
    return len(errors) == 0, values, errors


def validate(template: dict, fields: dict) -> Tuple[bool, dict, list[str]]:
    """单条校验（兼容旧调用）。"""
    return _validate_row(template, fields)


def validate_rows(template: dict, rows: list) -> Tuple[bool, list[dict], list[str]]:
    """多行校验。每行独立校验，错误带行号。

    返回 (ok, values_list, errors)。values_list 为每行归一化后的字段字典。
    """
    ok_all = True
    values_list: list[dict] = []
    errors: list[str] = []
    for i, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            ok_all = False
            errors.append(f"第 {i} 行不是对象(dict)，已跳过")
            continue
        ok, vals, errs = _validate_row(template, row)
        if not ok:
            ok_all = False
            for e in errs:
                errors.append(f"第 {i} 行：{e}")
        values_list.append(vals)
    return ok_all, values_list, errors
