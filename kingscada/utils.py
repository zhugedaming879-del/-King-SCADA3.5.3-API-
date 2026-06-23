# 统一处理数据类型
# kingscada/utils.py

from ctypes import cast, c_char_p, c_wchar_p, c_void_p

from .constants import *
from .scada_types import *


def _decode_narrow_string(raw):
    for encoding in ("utf-8", "gbk", "mbcs"):
        try:
            return raw.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace")


def _encode_narrow_string(value):
    if not isinstance(value, str):
        return value
    for encoding in ("mbcs", "gbk", "utf-8"):
        try:
            return value.encode(encoding)
        except (UnicodeEncodeError, LookupError):
            continue
    return value.encode("utf-8", errors="replace")


# ── 数据类型描述映射 ────────────────────────────
#     用于日志 / 调试时显示可读的类型名

_DATA_TYPE_NAMES = {
    KDB_VALUE_TYPE_BOOL:    "BOOL",
    KDB_VALUE_TYPE_INT8:    "INT8",
    KDB_VALUE_TYPE_UINT8:   "UINT8",
    KDB_VALUE_TYPE_INT16:   "INT16",
    KDB_VALUE_TYPE_UINT16:  "UINT16",
    KDB_VALUE_TYPE_INT32:   "INT32",
    KDB_VALUE_TYPE_UINT32:  "UINT32",
    KDB_VALUE_TYPE_INT64:   "INT64",
    KDB_VALUE_TYPE_UINT64:  "UINT64",
    KDB_VALUE_TYPE_FLOAT32: "FLOAT32",
    KDB_VALUE_TYPE_FLOAT64: "FLOAT64",
    KDB_VALUE_TYPE_STRING:  "STRING",
    KDB_VALUE_TYPE_WSTRING: "WSTRING",
}


def data_type_name(dt: int) -> str:
    """返回数据类型常量的可读名称"""
    return _DATA_TYPE_NAMES.get(dt, f"UNKNOWN({dt})")


# ── parse_value ────────────────────────────────

# 类型常量 → union 字段名速查表
_PARSE_TABLE = {
    KDB_VALUE_TYPE_BOOL:    "bitVal",
    KDB_VALUE_TYPE_INT8:    "i1Val",
    KDB_VALUE_TYPE_INT16:   "i2Val",
    KDB_VALUE_TYPE_INT32:   "i4Val",
    KDB_VALUE_TYPE_INT64:   "i8Val",
    KDB_VALUE_TYPE_UINT8:   "ui1Val",
    KDB_VALUE_TYPE_UINT16:  "ui2Val",
    KDB_VALUE_TYPE_UINT32:  "ui4Val",
    KDB_VALUE_TYPE_UINT64:  "ui8Val",
    KDB_VALUE_TYPE_FLOAT32: "r4Val",
    KDB_VALUE_TYPE_FLOAT64: "r8Val",
}


def parse_value(value):
    """
    从 KXTV_VALUE 中提取 Python 原生值
    """
    dt = value.DataType

    # 数值类型 — 速查表
    field = _PARSE_TABLE.get(dt)
    if field is not None:
        return getattr(value, field, None)

    # 字符串类型 — 需特殊处理 c_void_p cast
    if dt == KDB_VALUE_TYPE_STRING:
        ptr = value.strVal
        if ptr:
            return _decode_narrow_string(cast(ptr, c_char_p).value)
        return None

    if dt == KDB_VALUE_TYPE_WSTRING:
        ptr = value.wstrVal
        if ptr:
            return cast(ptr, c_wchar_p).value
        return None

    return None


# ── build_value ────────────────────────────────

def build_value(value):
    """
    将 Python 原生值构造为 KXTV_VALUE（自动推断数据类型）

    类型推断规则:
        bool   → BOOL
        int    → INT32
        float  → FLOAT64
        str    → WSTRING
    """

    v = KXTV_VALUE()

    # bool 必须在 int 前（bool 是 int 子类）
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
        _wstr = c_wchar_p(value)
        v.wstrVal = cast(_wstr, c_void_p)
        v._str_keepalive = _wstr

    else:
        raise TypeError(f"Unsupported type: {type(value)}")

    return v


# 类型常量 → (union字段名, 是否需要编码) 构建表
_BUILD_TABLE = {
    KDB_VALUE_TYPE_BOOL:    ("bitVal",  None),
    KDB_VALUE_TYPE_INT8:    ("i1Val",   None),
    KDB_VALUE_TYPE_INT16:   ("i2Val",   None),
    KDB_VALUE_TYPE_INT32:   ("i4Val",   None),
    KDB_VALUE_TYPE_INT64:   ("i8Val",   None),
    KDB_VALUE_TYPE_UINT8:   ("ui1Val",  None),
    KDB_VALUE_TYPE_UINT16:  ("ui2Val",  None),
    KDB_VALUE_TYPE_UINT32:  ("ui4Val",  None),
    KDB_VALUE_TYPE_UINT64:  ("ui8Val",  None),
    KDB_VALUE_TYPE_FLOAT32: ("r4Val",   None),
    KDB_VALUE_TYPE_FLOAT64: ("r8Val",   None),
    KDB_VALUE_TYPE_STRING:  ("strVal",  "narrow"),
    KDB_VALUE_TYPE_WSTRING: ("wstrVal", "wide"),
}


def build_value_ex(value, data_type=None):
    """
    构造 KXTV_VALUE，支持显式指定数据类型

    Args:
        value:    Python 原生值
        data_type: KDB_VALUE_TYPE_* 常量，为 None 时等同于 build_value()

    Returns:
        KXTV_VALUE 实例
    """

    if data_type is None:
        return build_value(value)

    v = KXTV_VALUE()
    v.DataType = data_type

    info = _BUILD_TABLE.get(data_type)
    if info is None:
        raise TypeError(f"Unsupported data_type: {data_type}")

    field, encoding = info

    if encoding is None:
        # 数值类型 — 直接赋值
        setattr(v, field, value)
    elif encoding == "narrow":
        _str = c_char_p(_encode_narrow_string(value))
        v.strVal = cast(_str, c_void_p)
        v._str_keepalive = _str
    elif encoding == "wide":
        _wstr = c_wchar_p(value)
        v.wstrVal = cast(_wstr, c_void_p)
        v._str_keepalive = _wstr

    return v
