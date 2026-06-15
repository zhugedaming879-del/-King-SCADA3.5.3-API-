# kingscada/types.py

from ctypes import *
from ctypes import c_void_p, c_int, c_char_p, c_ulong
KXTV_HANDLE = c_void_p


# =========================
# 连接参数
# =========================

class KXTV_CONNECTION_OPTION(Structure):
    _pack_ = 1

    _fields_ = [
        ("ServerName", c_wchar_p),
        ("ServerPort", c_wchar_p),

        ("UserName", c_wchar_p),
        ("Password", c_wchar_p),

        ("ApplicationName", c_wchar_p),
        ("ClientName", c_wchar_p),

        ("NetUserFlag", c_bool),

        ("NetworkTimeout", c_uint32),
        ("ConnectionFlags", c_uint32),

        ("Reserved1", c_uint32),
        ("Reserved2", c_uint32),

        ("Reserved3", c_wchar_p),
        ("Reserved4", c_wchar_p),
    ]


# =========================
# FILETIME
# =========================

class FILETIME(Structure):
    _pack_ = 1

    _fields_ = [
        ("dwLowDateTime", c_uint32),
        ("dwHighDateTime", c_uint32)
    ]


# =========================
# BLOB
# =========================

class KXTV_BLOB(Structure):
    _pack_ = 1

    _fields_ = [
        ("Len", c_uint32),
        ("Data", c_void_p)
    ]


# =========================
# Timestamp
# =========================

class KXTV_TIMESTAMP(Structure):
    _pack_ = 1

    _fields_ = [
        ("Seconds", c_uint32),
        ("Millisecs", c_uint16)
    ]


# =========================
# Value Union
# =========================

class KXTV_VALUE_UNION(Union):
    _pack_ = 1

    _fields_ = [

        ("bitVal", c_bool),

        ("i1Val", c_int8),
        ("i2Val", c_int16),
        ("i4Val", c_int32),
        ("i8Val", c_int64),

        ("ui1Val", c_uint8),
        ("ui2Val", c_uint16),
        ("ui4Val", c_uint32),
        ("ui8Val", c_uint64),

        ("r4Val", c_float),
        ("r8Val", c_double),

        ("strVal", c_void_p),
        ("wstrVal", c_void_p),

        ("blobVal", KXTV_BLOB),

        ("ftVal", FILETIME),

        ("tsVal", KXTV_TIMESTAMP),

        ("varVal", c_void_p),
    ]


# =========================
# Value
# =========================

class KXTV_VALUE(Structure):
    _pack_ = 1
    _anonymous_ = ("value",)

    _fields_ = [
        ("DataType", c_uint16),
        ("value", KXTV_VALUE_UNION)
    ]


# =========================
# 读取返回数据
# =========================

class KXTVTAG_DATA(Structure):
    _pack_ = 1

    _fields_ = [
        ("FieldValue", KXTV_VALUE),
        ("TimeStamp", FILETIME),
        ("QualityStamp", c_uint32)
    ]


# =========================
# 写入数据
# =========================

class KXTVTAG_SET_VALUEPACKET(Structure):
    _pack_ = 1

    _fields_ = [
        ("TagID", c_uint32),
        ("FieldValue", KXTV_VALUE),
        ("TimeStamp", FILETIME),
        ("QualityStamp", c_uint32),
    ]