from ctypes import *

# 基础类型
KXTV_BOOLEAN = c_bool
KXTV_UINT32 = c_uint32
KXTV_WSTR = c_wchar_p
KXTV_HANDLE = c_void_p

# 连接参数结构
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

dll = WinDLL(
    r"E:\KingSCADA3.53\SDK\API\实时库\kxTVAPI.dll"
)

# 初始化
ret = dll.KXTVAPIInitalize()
print("Init =", ret)

# 函数原型
dll.KXTVServerConnect.argtypes = [
    POINTER(KXTV_CONNECTION_OPTION),
    POINTER(KXTV_HANDLE)
]

dll.KXTVServerConnect.restype = c_int

# 构造连接参数
opt = KXTV_CONNECTION_OPTION()

opt.ServerName = "192.168.254.249"

# 参数配置
opt.ServerPort = "8800"

opt.UserName = "KVAdministrator"
opt.Password = "F93E1D6FA158C4D2153BC7F4B36CCD86"

opt.ApplicationName = "PythonTest"
opt.ClientName = "PythonTest"

opt.NetUserFlag = False
opt.NetworkTimeout = 0
opt.ConnectionFlags = 0x00000002
opt.Reserved1 = 1
opt.Reserved2 = 0
opt.Reserved3 = None
opt.Reserved4 = None

handle = KXTV_HANDLE()

ret = dll.KXTVServerConnect(
    byref(opt),
    byref(handle)
)

print("Connect Return =", ret)
print("Handle =", handle.value)

from ctypes import sizeof

print(
    sizeof(KXTV_CONNECTION_OPTION)
)
dll.KXTVTagGetTagIDbyName.argtypes = [
    KXTV_HANDLE,
    c_uint32,
    POINTER(c_wchar_p),
    POINTER(c_uint32),
    POINTER(c_uint32)
]
class FILETIME(Structure):
    _pack_ = 1
    _fields_ = [
        ("dwLowDateTime", c_uint32),
        ("dwHighDateTime", c_uint32)
    ]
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

        ("strVal", c_char_p),
        ("wstrVal", c_wchar_p),
    ]
class KXTV_VALUE(Structure):
    _pack_ = 1
    _anonymous_ = ("value",)

    _fields_ = [
        ("DataType", c_uint16),
        ("value", KXTV_VALUE_UNION)
    ]
class KXTVTAG_DATA(Structure):
    _pack_ = 1
    _fields_ = [
        ("FieldValue", KXTV_VALUE),
        ("TimeStamp", FILETIME),
        ("QualityStamp", c_uint32)
    ]
dll.KXTVTagGetTagValues.argtypes = [
    KXTV_HANDLE,
    c_uint32,
    POINTER(c_uint32),
    POINTER(KXTVTAG_DATA),
    POINTER(c_uint32)
]

dll.KXTVTagGetTagValues.restype = c_uint32

dll.KXTVTagGetTagIDbyName.restype = c_uint32
tag_name = "A1_测试_浮点数"

names = (c_wchar_p * 1)()
names[0] = tag_name

tag_ids = (c_uint32 * 1)()
errs = (c_uint32 * 1)()

ret = dll.KXTVTagGetTagIDbyName(
    handle,
    1,
    names,
    tag_ids,
    errs
)

print("GetTagID Return =", ret)
print("TagID =", tag_ids[0])
print("ErrorCode =", errs[0])
ids = (c_uint32 * 1)()
ids[0] = tag_ids[0]

values = (KXTVTAG_DATA * 1)()

errs = (c_uint32 * 1)()

ret = dll.KXTVTagGetTagValues(
    handle,
    1,
    ids,
    values,
    errs
)

print("\nReadTag Return =", ret)
print("ErrorCode =", errs[0])

data = values[0]

print("DataType =", data.FieldValue.DataType)
print("Quality =", data.QualityStamp)

print("r4Val =", data.FieldValue.r4Val)

from ctypes import sizeof

print("sizeof(KXTV_VALUE) =", sizeof(KXTV_VALUE))
print("sizeof(KXTVTAG_DATA) =", sizeof(KXTVTAG_DATA))
print("DataType offset =", KXTV_VALUE.DataType.offset)
print("value offset =", KXTV_VALUE.value.offset)
print("sizeof(KXTV_VALUE_UNION) =", sizeof(KXTV_VALUE_UNION))
print("sizeof(FILETIME) =", sizeof(FILETIME))
print("offset FieldValue =", KXTVTAG_DATA.FieldValue.offset)
print("offset TimeStamp =", KXTVTAG_DATA.TimeStamp.offset)
print("offset QualityStamp =", KXTVTAG_DATA.QualityStamp.offset)
print("DataType =", data.FieldValue.DataType)

print("r4Val =", data.FieldValue.r4Val)
print("r8Val =", data.FieldValue.r8Val)
print("wstrVal =", data.FieldValue.wstrVal)

