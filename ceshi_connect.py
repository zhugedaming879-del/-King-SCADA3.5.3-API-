from ctypes import *

# 基础类型
KXTV_BOOLEAN = c_bool
KXTV_UINT32 = c_uint32
KXTV_WSTR = c_wchar_p
KXTV_HANDLE = c_void_p

# 连接参数结构
class KXTV_CONNECTION_OPTION(Structure):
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

# 这里先用你的配置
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