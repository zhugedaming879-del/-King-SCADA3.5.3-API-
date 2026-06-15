# kingscada/client.py

from ctypes import (
    WinDLL,
    POINTER,
    byref,
    pointer,
    c_uint32,
    c_bool,
    c_wchar_p,
)

from .scada_types import *
from .constants import *
from .utils import parse_value, build_value, build_value_ex


# KingSCADA 中常见的 GOOD 质量戳
# 192 通常表示数据质量良好
GOOD_QUALITY = 192


class KingScadaClient:
    """
    KingSCADA 实时库客户端封装类

    主要功能：
    1. 初始化 KingSCADA SDK DLL
    2. 连接 / 断开 KingSCADA 实时库服务器
    3. 根据变量名查询 TagID
    4. 按变量名或 TagID 读取实时值
    5. 按变量名或 TagID 写入实时值
    6. 支持批量读写
    7. 支持上下文管理器 with 用法
    """

    def __init__(
        self,
        dll_path,
        server,
        port,
        user,
        password,
        enable_tag_cache=True,
    ):
        """
        初始化 KingSCADA 客户端对象

        Args:
            dll_path: KingSCADA 实时库 SDK DLL 路径，例如 kxTVAPI.dll
            server: KingSCADA 服务器 IP 或主机名
            port: KingSCADA 通信端口
            user: 登录用户名
            password: 登录密码或加密后的密码
            enable_tag_cache: 是否启用 TagID 缓存，默认启用

        注意：
            __init__ 只加载 DLL 和初始化函数原型，不会真正连接服务器。
            真正连接需要调用 connect()。
        """

        # 保存连接参数
        self.dll_path = dll_path
        self.server = server
        self.port = str(port)
        self.user = user
        self.password = password

        # 是否启用 TagID 缓存
        self.enable_tag_cache = enable_tag_cache

        # TagID 缓存，结构为：
        # {
        #     "变量名": TagID
        # }
        self._tag_id_cache = {}

        # 加载 KingSCADA SDK DLL
        try:
            self.dll = WinDLL(dll_path)
        except OSError as e:
            raise RuntimeError(
                f"加载 KingSCADA DLL 失败: {dll_path}, error={e}"
            )

        # KingSCADA 连接句柄
        self.handle = KXTV_HANDLE()

        # 标记 SDK API 是否已经初始化
        self._api_initialized = False

        # 初始化 DLL 函数原型
        self._init_functions()

    # ──────────────────────────────────────────────
    #  DLL 函数初始化
    # ──────────────────────────────────────────────

    def _require_function(self, name):
        """
        从 DLL 中获取必需函数

        Args:
            name: DLL 导出的函数名

        Returns:
            DLL 函数对象

        Raises:
            RuntimeError: 如果 DLL 中不存在该函数
        """

        if not hasattr(self.dll, name):
            raise RuntimeError(
                f"当前 DLL 中未找到必需函数: {name}"
            )

        return getattr(self.dll, name)

    def _init_functions(self):
        """
        初始化 KingSCADA SDK 中各个 DLL 函数的参数类型和返回值类型

        作用：
            ctypes 调用 DLL 时，需要明确指定 argtypes 和 restype，
            否则 Python 可能会按照默认 int 类型处理，导致参数错位、
            返回值错误、程序崩溃等问题。
        """

        # 初始化 SDK
        self.dll.KXTVAPIInitalize = self._require_function(
            "KXTVAPIInitalize"
        )
        self.dll.KXTVAPIInitalize.argtypes = []
        self.dll.KXTVAPIInitalize.restype = c_uint32

        # 反初始化 SDK
        # 注意：有些 SDK 版本可能没有这个函数，所以这里做兼容处理
        if hasattr(self.dll, "KXTVAPIUnInitalize"):
            self.dll.KXTVAPIUnInitalize.argtypes = []
            self.dll.KXTVAPIUnInitalize.restype = c_uint32

        # 连接服务器
        self.dll.KXTVServerConnect = self._require_function(
            "KXTVServerConnect"
        )
        self.dll.KXTVServerConnect.argtypes = [
            POINTER(KXTV_CONNECTION_OPTION),
            POINTER(KXTV_HANDLE),
        ]
        self.dll.KXTVServerConnect.restype = c_uint32

        # 断开服务器连接
        self.dll.KXTVServerDisconnect = self._require_function(
            "KXTVServerDisconnect"
        )
        self.dll.KXTVServerDisconnect.argtypes = [
            KXTV_HANDLE,
        ]
        self.dll.KXTVServerDisconnect.restype = c_uint32

        # 判断服务器是否仍然连接
        self.dll.KXTVServerIsConnected = self._require_function(
            "KXTVServerIsConnected"
        )
        self.dll.KXTVServerIsConnected.argtypes = [
            KXTV_HANDLE,
        ]
        self.dll.KXTVServerIsConnected.restype = c_bool

        # 根据变量名查询 TagID
        self.dll.KXTVTagGetTagIDbyName = self._require_function(
            "KXTVTagGetTagIDbyName"
        )
        self.dll.KXTVTagGetTagIDbyName.argtypes = [
            KXTV_HANDLE,
            c_uint32,
            POINTER(c_wchar_p),
            POINTER(c_uint32),
            POINTER(c_uint32),
        ]
        self.dll.KXTVTagGetTagIDbyName.restype = c_uint32

        # 根据 TagID 读取变量值
        self.dll.KXTVTagGetTagValues = self._require_function(
            "KXTVTagGetTagValues"
        )
        self.dll.KXTVTagGetTagValues.argtypes = [
            KXTV_HANDLE,
            c_uint32,
            POINTER(c_uint32),
            POINTER(KXTVTAG_DATA),
            POINTER(c_uint32),
        ]
        self.dll.KXTVTagGetTagValues.restype = c_uint32

        # 根据 TagID 写入变量值
        self.dll.KXTVTagSetTagValues2 = self._require_function(
            "KXTVTagSetTagValues2"
        )
        self.dll.KXTVTagSetTagValues2.argtypes = [
            KXTV_HANDLE,
            c_uint32,
            POINTER(KXTVTAG_SET_VALUEPACKET),
            POINTER(c_uint32),
        ]
        self.dll.KXTVTagSetTagValues2.restype = c_uint32

    # ──────────────────────────────────────────────
    #  通用内部工具方法
    # ──────────────────────────────────────────────

    def _check_ret(self, ret, action):
        """
        检查 DLL 函数调用返回值

        Args:
            ret: DLL 函数返回码
            action: 当前操作名称，用于错误提示

        Raises:
            RuntimeError: ret 非 0 时抛出异常
        """

        if ret != 0:
            raise RuntimeError(
                f"{action} failed, ret={ret}"
            )

    def _check_name(self, tag_name):
        """
        检查变量名是否合法

        Args:
            tag_name: KingSCADA 变量名

        Raises:
            ValueError: 变量名为空或类型错误
        """

        if not isinstance(tag_name, str):
            raise ValueError(
                f"tag_name 必须是字符串，当前类型: {type(tag_name)}"
            )

        if not tag_name.strip():
            raise ValueError(
                "tag_name 不能为空"
            )

    def _normalize_items(self, pairs, key_name="tag"):
        """
        将 dict 或 list[tuple] 统一转换成 list[tuple]

        Args:
            pairs: dict 或 [(key, value), ...]
            key_name: 用于错误提示的 key 名称

        Returns:
            list[tuple]

        示例：
            {"A": 1, "B": 2}
            转换为：
            [("A", 1), ("B", 2)]
        """

        if isinstance(pairs, dict):
            items = list(pairs.items())
        else:
            items = list(pairs)

        for item in items:
            if not isinstance(item, tuple) or len(item) != 2:
                raise ValueError(
                    f"批量写入参数格式错误，应为 ({key_name}, value)，实际为: {item}"
                )

        return items

    def _ensure_connected(self):
        """
        确保当前客户端已经连接 KingSCADA 服务器

        Raises:
            RuntimeError: 当前未连接时抛出异常
        """

        if not self.is_connected():
            raise RuntimeError(
                "KingSCADA is not connected"
            )

    # ──────────────────────────────────────────────
    #  连接管理
    # ──────────────────────────────────────────────

    def connect(self):
        """
        连接 KingSCADA 实时库服务器

        Returns:
            bool: True 表示连接成功

        连接流程：
            1. 如果已经连接，则直接返回 True
            2. 如果 SDK 未初始化，则先调用 KXTVAPIInitalize
            3. 构造 KXTV_CONNECTION_OPTION 连接参数
            4. 调用 KXTVServerConnect 建立连接
        """

        # 如果当前已经连接，则避免重复连接
        if self.is_connected():
            return True

        # 如果 SDK 尚未初始化，则先初始化 SDK
        if not self._api_initialized:
            ret = self.dll.KXTVAPIInitalize()
            self._check_ret(ret, "KXTVAPIInitalize")
            self._api_initialized = True

        # 构造连接参数结构体
        opt = KXTV_CONNECTION_OPTION()

        # 服务器地址和端口
        opt.ServerName = self.server
        opt.ServerPort = self.port

        # 登录账号和密码
        opt.UserName = self.user
        opt.Password = self.password

        # 应用程序名称和客户端名称
        opt.ApplicationName = "PythonSDK"
        opt.ClientName = "PythonSDK"

        # 是否使用网络用户标志
        opt.NetUserFlag = False

        # 网络超时时间，0 通常表示使用默认设置
        opt.NetworkTimeout = 0

        # 通信协议，这里使用 TCP/IP
        opt.ConnectionFlags = KXTV_PROTOCOL_TCPIP

        # SDK 保留字段，按照原代码保持默认设置
        opt.Reserved1 = 1
        opt.Reserved2 = 0
        opt.Reserved3 = None
        opt.Reserved4 = None

        # 调用 DLL 建立连接
        ret = self.dll.KXTVServerConnect(
            byref(opt),
            byref(self.handle),
        )
        self._check_ret(ret, "KXTVServerConnect")

        return True

    def disconnect(self):
        """
        断开 KingSCADA 服务器连接，并反初始化 SDK

        Returns:
            int: 0 表示正常，非 0 表示 DLL 返回错误码

        说明：
            即使断开连接失败，也会尽量重置本地 handle，
            避免客户端对象处于不一致状态。
        """

        ret = 0

        # 如果当前存在有效连接句柄，则调用断开连接接口
        if self.handle.value:
            ret = self.dll.KXTVServerDisconnect(
                self.handle
            )

            # 无论 DLL 返回是否成功，都重置本地句柄
            self.handle = KXTV_HANDLE()

        # 如果 SDK 已初始化，并且 DLL 提供反初始化函数，则调用反初始化
        if self._api_initialized and hasattr(self.dll, "KXTVAPIUnInitalize"):
            uninit_ret = self.dll.KXTVAPIUnInitalize()
            self._api_initialized = False

            # 如果前面的断开连接没有错误，则返回反初始化错误码
            if ret == 0:
                ret = uninit_ret

        # 清理 TagID 缓存，避免下次连接到不同工程时缓存污染
        self.clear_tag_cache()

        return ret

    def is_connected(self):
        """
        判断当前是否连接 KingSCADA 服务器

        Returns:
            bool: True 表示已连接，False 表示未连接
        """

        # 如果本地没有连接句柄，直接认为未连接
        if not self.handle.value:
            return False

        # 调用 DLL 判断真实连接状态
        return bool(
            self.dll.KXTVServerIsConnected(
                self.handle
            )
        )

    # ──────────────────────────────────────────────
    #  TagID 缓存管理
    # ──────────────────────────────────────────────

    def clear_tag_cache(self):
        """
        清空 TagID 缓存

        使用场景：
            1. KingSCADA 工程点表发生变化
            2. 重新连接到另一个服务器
            3. 怀疑缓存中的 TagID 已经过期
        """

        self._tag_id_cache.clear()

    # ──────────────────────────────────────────────
    #  TagID 查询
    # ──────────────────────────────────────────────

    def get_tag_id(self, tag_name):
        """
        根据变量名获取 TagID

        Args:
            tag_name: KingSCADA 变量名

        Returns:
            int: 变量对应的 TagID

        优化点：
            如果启用缓存，第一次查询后会缓存 TagID，
            后续重复读写同一变量时不需要再次查询。
        """

        self._check_name(tag_name)
        self._ensure_connected()

        # 如果启用缓存，并且缓存中已有该变量，则直接返回
        if self.enable_tag_cache and tag_name in self._tag_id_cache:
            return self._tag_id_cache[tag_name]

        # 缓存中不存在时，调用 DLL 查询
        tag_id = self._get_tag_id_uncached(tag_name)

        # 查询成功后写入缓存
        if self.enable_tag_cache:
            self._tag_id_cache[tag_name] = tag_id

        return tag_id

    def _get_tag_id_uncached(self, tag_name):
        """
        不使用缓存，直接调用 DLL 根据变量名查询 TagID

        Args:
            tag_name: KingSCADA 变量名

        Returns:
            int: TagID
        """

        # 构造变量名数组
        names = (c_wchar_p * 1)()
        names[0] = tag_name

        # 接收 TagID 的数组
        ids = (c_uint32 * 1)()

        # 接收每个变量查询错误码的数组
        errs = (c_uint32 * 1)()

        # 调用 DLL 查询 TagID
        ret = self.dll.KXTVTagGetTagIDbyName(
            self.handle,
            1,
            names,
            ids,
            errs,
        )
        self._check_ret(ret, "KXTVTagGetTagIDbyName")

        # 检查单个变量的错误码
        if errs[0] != 0:
            raise RuntimeError(
                f"Tag not found: {tag_name}, error={errs[0]}"
            )

        return ids[0]

    def get_tag_ids(self, tag_names):
        """
        批量根据变量名获取 TagID

        Args:
            tag_names: 变量名列表，例如 ["A", "B", "C"]

        Returns:
            dict[str, int]: {"变量名": TagID}

        说明：
            启用缓存时，会优先使用缓存；
            只有缓存中不存在的变量才会调用 DLL 查询。
        """

        if not tag_names:
            return {}

        self._ensure_connected()

        # 检查变量名合法性
        for name in tag_names:
            self._check_name(name)

        result = {}
        missing_names = []

        # 先从缓存中读取已有的 TagID
        for name in tag_names:
            if self.enable_tag_cache and name in self._tag_id_cache:
                result[name] = self._tag_id_cache[name]
            else:
                missing_names.append(name)

        # 如果所有变量都命中缓存，则直接返回
        if not missing_names:
            return result

        # 对未命中缓存的变量进行批量查询
        n = len(missing_names)

        names = (c_wchar_p * n)()
        for i, name in enumerate(missing_names):
            names[i] = name

        ids = (c_uint32 * n)()
        errs = (c_uint32 * n)()

        ret = self.dll.KXTVTagGetTagIDbyName(
            self.handle,
            n,
            names,
            ids,
            errs,
        )
        self._check_ret(ret, "KXTVTagGetTagIDbyName")

        # 检查每个变量的查询结果
        for i, name in enumerate(missing_names):
            if errs[i] != 0:
                raise RuntimeError(
                    f"Tag not found: {name}, error={errs[i]}"
                )

            tag_id = ids[i]
            result[name] = tag_id

            # 查询成功后写入缓存
            if self.enable_tag_cache:
                self._tag_id_cache[name] = tag_id

        return result

    # ──────────────────────────────────────────────
    #  读取功能
    # ──────────────────────────────────────────────

    def read(self, tag_name):
        """
        读取单个变量的值，只返回 value 字段

        Args:
            tag_name: KingSCADA 变量名

        Returns:
            变量值，例如 int、float、bool、str 等

        示例：
            value = client.read("A1_测试_浮点数")
        """

        return self.read_tag(tag_name)["value"]

    def read_tag(self, tag_name):
        """
        根据变量名读取单个变量的完整信息

        Args:
            tag_name: KingSCADA 变量名

        Returns:
            dict:
            {
                "tag_id": TagID,
                "tag_name": 变量名,
                "datatype": 数据类型,
                "quality": 质量戳,
                "value": 实时值
            }
        """

        tag_id = self.get_tag_id(tag_name)
        return self.read_tag_by_id(tag_id, tag_name)

    def read_tag_by_id(self, tag_id, tag_name=None):
        """
        根据 TagID 读取单个变量的完整信息

        Args:
            tag_id: KingSCADA 变量 ID
            tag_name: 变量名，可选，仅用于返回结果标注

        Returns:
            dict: 变量完整信息
        """

        self._ensure_connected()

        # 构造 TagID 数组
        ids = (c_uint32 * 1)()
        ids[0] = tag_id

        # 接收变量数据
        values = (KXTVTAG_DATA * 1)()

        # 接收错误码
        errs = (c_uint32 * 1)()

        # 调用 DLL 读取变量值
        ret = self.dll.KXTVTagGetTagValues(
            self.handle,
            1,
            ids,
            values,
            errs,
        )
        self._check_ret(ret, f"KXTVTagGetTagValues ID={tag_id}")

        # 检查该变量读取错误码
        if errs[0] != 0:
            raise RuntimeError(
                f"ReadTag error, ID={tag_id}, error={errs[0]}"
            )

        # 取出 DLL 返回的数据结构
        data = values[0]

        # 解析 FieldValue 为 Python 类型
        value = parse_value(data.FieldValue)

        return {
            "tag_id": tag_id,
            "tag_name": tag_name,
            "datatype": data.FieldValue.DataType,
            "quality": data.QualityStamp,
            "value": value,
        }

    def read_tags_by_id(self, tag_ids):
        """
        批量根据 TagID 读取变量

        Args:
            tag_ids: TagID 列表，例如 [1001, 1002, 1003]

        Returns:
            list[dict]: 每个元素结构与 read_tag_by_id 返回值一致
        """

        if not tag_ids:
            return []

        self._ensure_connected()

        n = len(tag_ids)

        # 构造 TagID 数组
        ids = (c_uint32 * n)()
        for i, tid in enumerate(tag_ids):
            ids[i] = tid

        # 接收多个变量的数据
        values = (KXTVTAG_DATA * n)()

        # 接收每个变量的错误码
        errs = (c_uint32 * n)()

        # 调用 DLL 批量读取
        ret = self.dll.KXTVTagGetTagValues(
            self.handle,
            n,
            ids,
            values,
            errs,
        )
        self._check_ret(ret, "KXTVTagGetTagValues batch")

        results = []

        # 逐个解析读取结果
        for i, tid in enumerate(tag_ids):
            if errs[i] != 0:
                raise RuntimeError(
                    f"ReadTag error, ID={tid}, error={errs[i]}"
                )

            data = values[i]

            results.append({
                "tag_id": tid,
                "tag_name": None,
                "datatype": data.FieldValue.DataType,
                "quality": data.QualityStamp,
                "value": parse_value(data.FieldValue),
            })

        return results

    def read_tags(self, tag_names):
        """
        批量根据变量名读取变量

        Args:
            tag_names: 变量名列表，例如 ["A", "B", "C"]

        Returns:
            list[dict]: 变量读取结果列表，顺序与 tag_names 一致
        """

        if not tag_names:
            return []

        # 批量查询变量名对应的 TagID
        name_id_map = self.get_tag_ids(tag_names)

        # 按输入变量名顺序组织 TagID，保证返回结果顺序一致
        ordered_ids = [
            name_id_map[name]
            for name in tag_names
        ]

        # 按 TagID 批量读取
        results = self.read_tags_by_id(ordered_ids)

        # 回填变量名
        for i, name in enumerate(tag_names):
            results[i]["tag_name"] = name

        return results

    # ──────────────────────────────────────────────
    #  写入功能
    # ──────────────────────────────────────────────

    def write_tag(self, tag_name, value, quality=GOOD_QUALITY):
        """
        根据变量名写入单个变量

        Args:
            tag_name: KingSCADA 变量名
            value: 要写入的值
            quality: 质量戳，默认 GOOD_QUALITY，也就是 192

        Returns:
            bool: True 表示写入成功
        """

        tag_id = self.get_tag_id(tag_name)
        return self.write_tag_by_id(tag_id, value, quality)

    def write_tag_by_id(self, tag_id, value, quality=GOOD_QUALITY):
        """
        根据 TagID 写入单个变量

        Args:
            tag_id: KingSCADA 变量 ID
            value: 要写入的值
            quality: 质量戳

        Returns:
            bool: True 表示写入成功

        说明：
            该方法使用 build_value(value) 自动推断数据类型。
        """

        self._ensure_connected()

        # 构造写入数据包
        packet = KXTVTAG_SET_VALUEPACKET()

        # 设置目标 TagID
        packet.TagID = tag_id

        # 根据 Python 值自动构造 KingSCADA FieldValue
        packet.FieldValue = build_value(value)

        # 时间戳置 0，通常表示使用当前时间或由服务端处理
        packet.TimeStamp.dwLowDateTime = 0
        packet.TimeStamp.dwHighDateTime = 0

        # 设置质量戳
        packet.QualityStamp = quality

        # 接收写入错误码
        errs = (c_uint32 * 1)()

        # 调用 DLL 写入单个变量
        ret = self.dll.KXTVTagSetTagValues2(
            self.handle,
            1,
            pointer(packet),
            errs,
        )
        self._check_ret(ret, f"KXTVTagSetTagValues2 ID={tag_id}")

        # 检查该变量写入错误码
        if errs[0] != 0:
            raise RuntimeError(
                f"WriteTag error, ID={tag_id}, error={errs[0]}"
            )

        return True

    def write_tag_by_id_ex(
        self,
        tag_id,
        value,
        data_type=None,
        quality=GOOD_QUALITY,
    ):
        """
        根据 TagID 写入单个变量，支持显式指定数据类型

        Args:
            tag_id: KingSCADA 变量 ID
            value: 要写入的值
            data_type: KingSCADA 数据类型常量，为 None 时自动推断
            quality: 质量戳

        Returns:
            bool: True 表示写入成功

        使用场景：
            当 Python 值无法准确推断 KingSCADA 目标类型时，
            可以使用该方法显式指定数据类型。
        """

        self._ensure_connected()

        # 构造写入数据包
        packet = KXTVTAG_SET_VALUEPACKET()

        # 设置目标 TagID
        packet.TagID = tag_id

        # 使用扩展构造函数，允许显式指定数据类型
        packet.FieldValue = build_value_ex(value, data_type)

        # 时间戳置 0
        packet.TimeStamp.dwLowDateTime = 0
        packet.TimeStamp.dwHighDateTime = 0

        # 设置质量戳
        packet.QualityStamp = quality

        # 接收错误码
        errs = (c_uint32 * 1)()

        # 调用 DLL 写入
        ret = self.dll.KXTVTagSetTagValues2(
            self.handle,
            1,
            pointer(packet),
            errs,
        )
        self._check_ret(ret, f"KXTVTagSetTagValues2 ID={tag_id}")

        if errs[0] != 0:
            raise RuntimeError(
                f"WriteTag error, ID={tag_id}, error={errs[0]}"
            )

        return True

    def write_tags_by_id(self, tag_id_value_pairs, quality=GOOD_QUALITY):
        """
        批量根据 TagID 写入变量

        Args:
            tag_id_value_pairs:
                支持两种格式：

                1. dict:
                   {
                       1001: 12.3,
                       1002: 45
                   }

                2. list[tuple]:
                   [
                       (1001, 12.3),
                       (1002, 45)
                   ]

            quality: 质量戳

        Returns:
            bool: True 表示全部写入成功
        """

        # 统一参数格式
        items = self._normalize_items(
            tag_id_value_pairs,
            key_name="tag_id",
        )

        if not items:
            return True

        self._ensure_connected()

        n = len(items)

        # 构造写入数据包数组
        packets = (KXTVTAG_SET_VALUEPACKET * n)()

        # 填充每个写入数据包
        for i, (tid, val) in enumerate(items):
            packets[i].TagID = tid
            packets[i].FieldValue = build_value(val)

            # 时间戳置 0
            packets[i].TimeStamp.dwLowDateTime = 0
            packets[i].TimeStamp.dwHighDateTime = 0

            # 设置质量戳
            packets[i].QualityStamp = quality

        # 接收每个点位的写入错误码
        errs = (c_uint32 * n)()

        # 调用 DLL 批量写入
        ret = self.dll.KXTVTagSetTagValues2(
            self.handle,
            n,
            packets,
            errs,
        )
        self._check_ret(ret, "KXTVTagSetTagValues2 batch")

        # 检查每个点位是否写入成功
        for i, (tid, _) in enumerate(items):
            if errs[i] != 0:
                raise RuntimeError(
                    f"WriteTag error, ID={tid}, error={errs[i]}"
                )

        return True

    def write_tags(self, tag_value_pairs, quality=GOOD_QUALITY):
        """
        批量根据变量名写入变量

        Args:
            tag_value_pairs:
                支持两种格式：

                1. dict:
                   {
                       "A1_测试_浮点数": 35.0,
                       "A1_测试_整形": 20
                   }

                2. list[tuple]:
                   [
                       ("A1_测试_浮点数", 35.0),
                       ("A1_测试_整形", 20)
                   ]

            quality: 质量戳

        Returns:
            bool: True 表示全部写入成功
        """

        # 统一参数格式
        items = self._normalize_items(
            tag_value_pairs,
            key_name="tag_name",
        )

        if not items:
            return True

        # 检查变量名是否合法
        for name, _ in items:
            self._check_name(name)

        # 提取所有变量名
        names = [
            name
            for name, _ in items
        ]

        # 批量查询变量名对应的 TagID
        name_id_map = self.get_tag_ids(names)

        # 转换为 TagID 写入格式
        id_value_pairs = [
            (name_id_map[name], value)
            for name, value in items
        ]

        # 按 TagID 批量写入
        return self.write_tags_by_id(
            id_value_pairs,
            quality,
        )

    # ──────────────────────────────────────────────
    #  上下文管理器
    # ──────────────────────────────────────────────

    def __enter__(self):
        """
        进入 with 上下文时自动连接 KingSCADA

        示例：
            with KingScadaClient(...) as client:
                print(client.read("A1_测试_浮点数"))
        """

        self.connect()
        return self

    def __exit__(self, exc_type, exc, traceback):
        """
        退出 with 上下文时自动断开连接

        Args:
            exc_type: 异常类型
            exc: 异常对象
            traceback: 异常堆栈

        Returns:
            False 表示不吞掉异常，异常会继续向外抛出
        """

        self.disconnect()

        # 返回 False，表示如果 with 块中发生异常，继续抛给调用方
        return False
