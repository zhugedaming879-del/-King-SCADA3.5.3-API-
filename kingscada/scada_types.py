# kingscada/scada_types.py
"""
KingSCADA 实时库 SDK C 结构体定义 (ctypes)

与 kxTVAPI.dll 的数据结构严格对齐，包含:
  - 连接参数
  - FILETIME / TIMESTAMP / BLOB
  - KXTV_VALUE_UNION / KXTV_VALUE (读写共用)
  - KXTVTAG_DATA (读取返回)
  - KXTVTAG_SET_VALUEPACKET (写入入参)
"""

from ctypes import (
    Structure,
    Union,
    c_void_p,
    c_bool,
    c_int8,
    c_int16,
    c_int32,
    c_int64,
    c_uint8,
    c_uint16,
    c_uint32,
    c_uint64,
    c_float,
    c_double,
    c_wchar_p,
)

# ── 句柄基础类型 ────────────────────────────────

KXTV_HANDLE = c_void_p

# ── 连接参数 ────────────────────────────────────

class KXTV_CONNECTION_OPTION(Structure):
    _pack_ = 1

    _fields_ = [
        ("ServerName",      c_wchar_p),
        ("ServerPort",      c_wchar_p),
        ("UserName",        c_wchar_p),
        ("Password",        c_wchar_p),
        ("ApplicationName", c_wchar_p),
        ("ClientName",      c_wchar_p),
        ("NetUserFlag",     c_bool),
        ("NetworkTimeout",  c_uint32),
        ("ConnectionFlags", c_uint32),
        ("Reserved1",       c_uint32),
        ("Reserved2",       c_uint32),
        ("Reserved3",       c_wchar_p),
        ("Reserved4",       c_wchar_p),
    ]

# ── FILETIME ────────────────────────────────────

class FILETIME(Structure):
    _pack_ = 1
    _fields_ = [
        ("dwLowDateTime",  c_uint32),
        ("dwHighDateTime", c_uint32),
    ]

# ── BLOB ────────────────────────────────────────

class KXTV_BLOB(Structure):
    _pack_ = 1
    _fields_ = [
        ("Len",  c_uint32),
        ("Data", c_void_p),
    ]

# ── TIMESTAMP ───────────────────────────────────

class KXTV_TIMESTAMP(Structure):
    _pack_ = 1
    _fields_ = [
        ("Seconds",   c_uint32),
        ("Millisecs", c_uint16),
    ]

# ── KXTV_VALUE_UNION ────────────────────────────
#    字符串字段使用 c_void_p 而非 c_wchar_p，
#    原因：避免 ctypes 自动管理 DLL 内部内存生命周期导致崩溃。
#    读写时通过 utils.py 中的 cast 手动解引用 / 构造。

class KXTV_VALUE_UNION(Union):
    _pack_ = 1
    _fields_ = [
        ("bitVal",  c_bool),
        ("i1Val",   c_int8),
        ("i2Val",   c_int16),
        ("i4Val",   c_int32),
        ("i8Val",   c_int64),
        ("ui1Val",  c_uint8),
        ("ui2Val",  c_uint16),
        ("ui4Val",  c_uint32),
        ("ui8Val",  c_uint64),
        ("r4Val",   c_float),
        ("r8Val",   c_double),
        ("strVal",  c_void_p),
        ("wstrVal", c_void_p),
        ("blobVal", KXTV_BLOB),
        ("ftVal",   FILETIME),
        ("tsVal",   KXTV_TIMESTAMP),
        ("varVal",  c_void_p),
    ]

# ── KXTV_VALUE ──────────────────────────────────

class KXTV_VALUE(Structure):
    _pack_ = 1
    _anonymous_ = ("value",)
    _fields_ = [
        ("DataType", c_uint16),
        ("value",    KXTV_VALUE_UNION),
    ]

# ── KXTVTAG_DATA (读取返回) ─────────────────────

class KXTVTAG_DATA(Structure):
    _pack_ = 1
    _fields_ = [
        ("FieldValue",   KXTV_VALUE),
        ("TimeStamp",    FILETIME),
        ("QualityStamp", c_uint32),
    ]

# ── KXTVTAG_SET_VALUEPACKET (写入入参) ──────────

class KXTVTAG_SET_VALUEPACKET(Structure):
    _pack_ = 1
    _fields_ = [
        ("TagID",        c_uint32),
        ("FieldValue",   KXTV_VALUE),
        ("TimeStamp",    FILETIME),
        ("QualityStamp", c_uint32),
    ]


__all__ = [
    "KXTV_HANDLE",
    "KXTV_CONNECTION_OPTION",
    "FILETIME",
    "KXTV_BLOB",
    "KXTV_TIMESTAMP",
    "KXTV_VALUE_UNION",
    "KXTV_VALUE",
    "KXTVTAG_DATA",
    "KXTVTAG_SET_VALUEPACKET",
]
