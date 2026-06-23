"""
web/backend/validation.py — 请求参数校验工具

提供简洁的校验函数，统一抛出 HTTPError。
"""
from typing import Any, List, Optional
from .exceptions import HTTPError


def require_fields(body: dict, *fields: str) -> None:
    """检查必填字段是否存在且非空"""
    for field in fields:
        val = body.get(field)
        if val is None or (isinstance(val, (str, list, dict)) and not val):
            raise HTTPError(f"缺少必填参数: {field}", 400, code="MISSING_FIELD")


def require_one_of(body: dict, *fields: str, message: str = "") -> None:
    """至少有一个字段存在且非空"""
    for field in fields:
        val = body.get(field)
        if val is not None and (not isinstance(val, (str, list, dict)) or val):
            return
    raise HTTPError(message or f"至少需要提供以下参数之一: {', '.join(fields)}",
                    400, code="MISSING_FIELD")


def require_type(value: Any, expected_type: type, field_name: str) -> None:
    """检查值的类型"""
    if not isinstance(value, expected_type):
        raise HTTPError(
            f"参数 {field_name} 类型错误: 期望 {expected_type.__name__}",
            400, code="TYPE_ERROR"
        )


def require_positive_int(value: Any, field_name: str) -> int:
    """检查值是否为正整数并返回"""
    try:
        v = int(value)
        if v > 0:
            return v
    except (ValueError, TypeError):
        pass
    raise HTTPError(f"参数 {field_name} 应为正整数", 400, code="INVALID_VALUE")


def require_list_of_int(value: Any, field_name: str) -> List[int]:
    """检查值是否为整数列表"""
    if not isinstance(value, list):
        raise HTTPError(f"参数 {field_name} 应为数组", 400, code="TYPE_ERROR")
    result = []
    for item in value:
        try:
            result.append(int(item))
        except (ValueError, TypeError):
            raise HTTPError(
                f"参数 {field_name} 包含无效值: {item}",
                400, code="INVALID_VALUE"
            )
    return result


def require_range(value: Any, min_val: float, max_val: float, field_name: str) -> None:
    """检查数值范围"""
    try:
        v = float(value)
        if v < min_val or v > max_val:
            raise HTTPError(
                f"参数 {field_name}={v} 超出范围 [{min_val}, {max_val}]",
                400, code="OUT_OF_RANGE"
            )
    except (ValueError, TypeError):
        raise HTTPError(f"参数 {field_name} 应为数值", 400, code="TYPE_ERROR")
