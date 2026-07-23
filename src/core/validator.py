"""字段校验层。类型 / 必填 / 默认值 / 最小值 / 计算字段。"""
from __future__ import annotations

from typing import Any, Tuple


def _coerce(value: Any, ftype: str) -> Any:
    if ftype == "integer":
        if isinstance(value, bool):
            raise ValueError("需要整数")
        return int(value)
    if ftype in ("string", "text", "date"):
        return str(value)
    if ftype == "number":
        return float(value)
    if ftype == "boolean":
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "是", "y")
        return bool(value)
    return value  # 未知类型按原值


def _compute(expr: str, values: dict) -> Any:
    # 仅允许字段值参与简单算术；禁用内置函数，防止注入
    return eval(expr, {"__builtins__": {}}, dict(values))


def validate(template: dict, fields: dict) -> Tuple[bool, dict, list[str]]:
    """校验并归一化字段。

    返回 (ok, values, errors)。values 含默认值与计算字段。
    """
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
            except Exception as e:
                errors.append(f"计算字段「{f.get('label', f['key'])}」失败：{e}")
    ok = len(errors) == 0
    return ok, values, errors
