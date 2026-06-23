"""
services/base.py — SCADA 服务抽象基类

定义 MockScadaService 和 RealScadaService 的接口契约。
"""
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any


class BaseScadaService(ABC):
    """SCADA 实时数据服务抽象接口"""

    DEFAULT_LIMITS = {
        "INT32": ("0", "10000"),
        "FLOAT": ("0.0", "100.0"),
        "DOUBLE": ("0.0", "100.0"),
        "DISC": ("0", "1"),
    }

    # ── 连接状态 ──────────────────────────────────

    @property
    @abstractmethod
    def connected(self) -> bool:
        """当前是否已连接到 SCADA 服务器"""
        ...

    @property
    @abstractmethod
    def tag_count(self) -> int:
        """已导入的变量总数"""
        ...

    @property
    def last_error(self) -> str:
        """最近一次连接或读写错误"""
        return ""

    @property
    def dll_available(self) -> bool:
        """真实 DLL 是否可用；Mock 服务默认返回 True"""
        return True

    def connect(self, config: Optional[dict] = None) -> dict:
        """建立连接；Mock 服务可实现为就绪状态切换"""
        return {"connected": self.connected, "message": "SCADA 已就绪"}

    def disconnect(self) -> dict:
        """断开连接"""
        return {"connected": self.connected, "message": "SCADA 已断开"}

    def test_connection(self, config: Optional[dict] = None) -> dict:
        """测试连接，不要求持久改变当前连接状态"""
        return {"connected": self.connected, "message": "连接状态正常"}

    @classmethod
    def default_limits_for_type(cls, data_type: str) -> tuple[str, str]:
        return cls.DEFAULT_LIMITS.get((data_type or "").upper(), ("", ""))

    @classmethod
    def normalize_tag_metadata(cls, tag: dict) -> dict:
        """补齐标准元数据字段，并为空上下限写入类型默认值。"""
        if not isinstance(tag, dict):
            return tag
        tag["unit"] = "" if tag.get("unit") is None else str(tag.get("unit", ""))
        tag["group"] = "" if tag.get("group") is None else str(tag.get("group", ""))
        tag["description"] = "" if tag.get("description") is None else str(tag.get("description", ""))
        tag["defaultValue"] = "" if tag.get("defaultValue") is None else str(tag.get("defaultValue", ""))
        mn, mx = cls.default_limits_for_type(tag.get("dataType", ""))
        if tag.get("minValue") in (None, "", "None"):
            tag["minValue"] = mn
        else:
            tag["minValue"] = str(tag.get("minValue"))
        if tag.get("maxValue") in (None, "", "None"):
            tag["maxValue"] = mx
        else:
            tag["maxValue"] = str(tag.get("maxValue"))
        return tag

    @staticmethod
    def _limit_to_float(value):
        if value in (None, "", "None"):
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None

    @classmethod
    def clamp_value_to_limits(cls, value: Any, data_type: str, tag: dict) -> tuple[Any, bool]:
        """Clamp numeric write values to tag minValue/maxValue. Strings are not clamped."""
        dt = (data_type or "").upper()
        if dt in ("STRING", "WSTRING") or not isinstance(value, (int, float, bool)):
            return value, False

        if dt in ("BOOL", "DISC"):
            original = value
            numeric = 1.0 if value is True else 0.0 if value is False else float(value)
            clamped = 1 if numeric >= 1 else 0
            return clamped, clamped != original

        mn = cls._limit_to_float((tag or {}).get("minValue"))
        mx = cls._limit_to_float((tag or {}).get("maxValue"))
        if mn is None and mx is None:
            return value, False

        original = value
        clamped = float(value)
        if mn is not None and clamped < mn:
            clamped = mn
        if mx is not None and clamped > mx:
            clamped = mx

        if dt in ("INT8", "INT16", "INT32", "INT64", "UINT8", "UINT16", "UINT32", "UINT64"):
            clamped = int(clamped)

        return clamped, clamped != original

    @classmethod
    def format_value_for_display(cls, value: Any, data_type: str) -> str:
        """Return the UI/API display text for a SCADA value."""
        if value is None:
            return ""
        dt = (data_type or "").upper()
        if dt in ("BOOL", "DISC"):
            if isinstance(value, str):
                text = value.strip().lower()
                if text in ("true", "yes", "on"):
                    return "true"
                if text in ("false", "no", "off"):
                    return "false"
                try:
                    return "true" if float(text) >= 1 else "false"
                except ValueError:
                    return value
            return "true" if bool(value) else "false"
        return str(value)

    # ── Tag 元数据管理 ────────────────────────────

    @abstractmethod
    def get_all_tags(self) -> List[dict]:
        """获取所有已导入变量的元数据列表"""
        ...

    @abstractmethod
    def get_tag(self, tag_id: int) -> Optional[dict]:
        """根据 tag_id 查询变量元数据"""
        ...

    @abstractmethod
    def get_tag_by_name(self, name: str) -> Optional[dict]:
        """根据变量名查询变量元数据"""
        ...

    @abstractmethod
    def import_tags(self, tags: List[dict]) -> dict:
        """
        导入 CSV 解析得到的 tag 元数据

        Args:
            tags: tag 元数据列表，每个元素包含 id/name/dataType 等字段

        Returns:
            {"total": N, "added": N, "updated": N, "skipped": N}
        """
        ...

    def save_tag(self, tag_id: int, updates: dict) -> Optional[dict]:
        """更新单个 tag 元数据（unit, group, description, minValue, maxValue）"""
        tag = self.get_tag(tag_id)
        if not tag:
            return None
        allowed = ("unit", "group", "description", "minValue", "maxValue")
        for k in allowed:
            if k in updates:
                tag[k] = str(updates[k]) if updates[k] is not None else ""
        self.normalize_tag_metadata(tag)
        return tag

    def upsert_tag(self, tag: dict, original_tag_id: Optional[int] = None) -> Optional[dict]:
        """新增或完整更新 tag 元数据，支持编辑时修改 ID。"""
        if not isinstance(tag, dict):
            return None
        tid = int(tag.get("tag_id", tag.get("id", 0)) or 0)
        if tid <= 0:
            return None
        normalized = {
            "id": tid,
            "name": str(tag.get("tag_name", tag.get("name", f"Tag_{tid}"))),
            "dataType": str(tag.get("data_type", tag.get("dataType", ""))),
            "description": str(tag.get("description", "")),
            "defaultValue": str(tag.get("default_value", tag.get("defaultValue", ""))),
            "unit": str(tag.get("unit", "")),
            "group": str(tag.get("group", "")),
            "minValue": str(tag.get("min_value", tag.get("minValue", ""))),
            "maxValue": str(tag.get("max_value", tag.get("maxValue", ""))),
        }
        self.normalize_tag_metadata(normalized)
        if original_tag_id is not None:
            old_tid = int(original_tag_id)
            if old_tid != tid:
                self.delete_tags([old_tid])
        self.import_tags([normalized])
        return self.get_tag(tid)

    def delete_tags(self, tag_ids: List[int]) -> int:
        """删除指定 tag 元数据，返回成功删除数量"""
        return 0  # 基类默认不支持

    def batch_update_tags(self, tag_ids: List[int], updates: dict) -> int:
        """批量更新 tag 元数据，返回成功更新数量"""
        count = 0
        for tid in tag_ids:
            if self.save_tag(tid, updates) is not None:
                count += 1
        return count

    # ── 数据读写 ──────────────────────────────────

    @abstractmethod
    def read_tags(self, tag_ids: List[int]) -> List[dict]:
        """
        批量读取变量实时值

        Returns:
            [{"tag_id": int, "tag_name": str, "value": str, "dataType": str,
              "quality": int, "qualityText": str, "status": str,
              "elapsed_ms": float, "timestamp": str}, ...]
        """
        ...

    @abstractmethod
    def write_tag(self, tag_id: int, value: Any) -> dict:
        """
        写入单个变量

        Returns:
            {"tag_id": int, "tag_name": str, "value": str, "status": str,
             "elapsed_ms": float, "timestamp": str, "error": str or None}
        """
        ...

    def write_tags(self, tag_value_pairs: Dict[int, Any]) -> List[dict]:
        """批量写入，默认逐点调用，子类可覆盖为真正批量写入"""
        return [self.write_tag(int(tag_id), value) for tag_id, value in tag_value_pairs.items()]
