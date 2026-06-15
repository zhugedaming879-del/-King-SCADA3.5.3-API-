# 统一处理数据类型
# kingscada/utils.py

from ctypes import cast, c_char_p, c_wchar_p, c_void_p

from .constants import *
from .scada_types import *


def parse_value(value):
    """
    从 KXTV_VALUE 中提取 Python 原生值
    """

    dt = value.DataType

    # ── 布尔 ──
    if dt == KDB_VALUE_TYPE_BOOL:
        return value.bitVal

    # ── 有符号整数 ──
    elif dt == KDB_VALUE_TYPE_INT8:
        return value.i1Val
    elif dt == KDB_VALUE_TYPE_INT16:
        return value.i2Val
    elif dt == KDB_VALUE_TYPE_INT32:
        return value.i4Val
    elif dt == KDB_VALUE_TYPE_INT64:
        return value.i8Val

    # ── 无符号整数 ──
    elif dt == KDB_VALUE_TYPE_UINT8:
        return value.ui1Val
    elif dt == KDB_VALUE_TYPE_UINT16:
        return value.ui2Val
    elif dt == KDB_VALUE_TYPE_UINT32:
        return value.ui4Val
    elif dt == KDB_VALUE_TYPE_UINT64:
        return value.ui8Val

    # ── 浮点 ──
    elif dt == KDB_VALUE_TYPE_FLOAT32:
        return value.r4Val
    elif dt == KDB_VALUE_TYPE_FLOAT64:
        return value.r8Val

    # ── 字符串（union 中存的是 c_void_p，需要转回指针再取值） ──
    elif dt == KDB_VALUE_TYPE_STRING:
        ptr = value.strVal  # int 或 None
        if ptr:
            return cast(ptr, c_char_p).value
        return None

    elif dt == KDB_VALUE_TYPE_WSTRING:
        ptr = value.wstrVal  # int 或 None
        if ptr:
            return cast(ptr, c_wchar_p).value
        return None

    return None


def build_value(value):
    """
    将 Python 原生值构造为 KXTV_VALUE（用于写入）
    """

    v = KXTV_VALUE()

    # bool 必须在 int 之前判断（bool 是 int 子类）
    if isinstance(value, bool):
        v.DataType = KDB_VALUE_TYPE_BOOL
        v.bitVal = value

    elif isinstance(value, int):
        v.DataType = KDB_VALUE_TYPE_INT32
        v.i4Val = value

    elif isinstance(value, float):
        v.DataType = KDB_VALUE_TYPE_FLOAT64
        v.r8Val = value

    elif isinstance(value, str):
        v.DataType = KDB_VALUE_TYPE_WSTRING
        # union 中 wstrVal 为 c_void_p，需要通过 cast 存入指针地址
        _wstr = c_wchar_p(value)
        v.wstrVal = cast(_wstr, c_void_p)
        v._str_keepalive = _wstr   # 防止 _wstr 被 GC 后指针失效

    else:
        raise TypeError(
            f"Unsupported type: {type(value)}"
        )

    return v


def build_value_ex(value, data_type=None):
    """
    构造 KXTV_VALUE，支持显式指定数据类型

    Args:
        value: Python 原生值
        data_type: KDB_VALUE_TYPE_* 常量，为 None 时自动推断

    Returns:
        KXTV_VALUE 实例
    """

    if data_type is None:
        return build_value(value)

    v = KXTV_VALUE()
    v.DataType = data_type

    if data_type == KDB_VALUE_TYPE_BOOL:
        v.bitVal = value

    elif data_type in (KDB_VALUE_TYPE_INT8,):
        v.i1Val = value
    elif data_type in (KDB_VALUE_TYPE_INT16,):
        v.i2Val = value
    elif data_type in (KDB_VALUE_TYPE_INT32,):
        v.i4Val = value
    elif data_type in (KDB_VALUE_TYPE_INT64,):
        v.i8Val = value

    elif data_type in (KDB_VALUE_TYPE_UINT8,):
        v.ui1Val = value
    elif data_type in (KDB_VALUE_TYPE_UINT16,):
        v.ui2Val = value
    elif data_type in (KDB_VALUE_TYPE_UINT32,):
        v.ui4Val = value
    elif data_type in (KDB_VALUE_TYPE_UINT64,):
        v.ui8Val = value

    elif data_type in (KDB_VALUE_TYPE_FLOAT32,):
        v.r4Val = value
    elif data_type in (KDB_VALUE_TYPE_FLOAT64,):
        v.r8Val = value

    elif data_type == KDB_VALUE_TYPE_STRING:
        _str = c_char_p(value.encode("utf-8") if isinstance(value, str) else value)
        v.strVal = cast(_str, c_void_p)
        v._str_keepalive = _str

    elif data_type == KDB_VALUE_TYPE_WSTRING:
        _wstr = c_wchar_p(value)
        v.wstrVal = cast(_wstr, c_void_p)
        v._str_keepalive = _wstr

    else:
        raise TypeError(f"Unsupported data_type: {data_type}")

    return v
