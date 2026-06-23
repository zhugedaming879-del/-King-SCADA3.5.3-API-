"""
web/backend/services/mock_scada.py — Mock SCADA 实时数据服务

模拟 KingSCADA 实时库行为: 维护一组变量的实时值，支持读取/写入，
值随时间缓慢变化以模拟真实信号。
"""
import os
import random
import threading
import time
from datetime import datetime
from typing import Dict, List, Optional, Any

from .base import BaseScadaService

# ── 预设 Demo Tag 数据 ───────────────────────────

_DEMO_TAGS = [
    {"id": 17952, "name": "A1_测试_浮点数",  "dataType": "DOUBLE", "unit": "",   "group": "Group1", "min": 0,    "max": 999999999, "init": 20.0},
    {"id": 17953, "name": "A1_测试_整形",    "dataType": "INT32",  "unit": "",   "group": "Group1", "min": 0,    "max": 999999999, "init": 0},
    {"id": 17954, "name": "A1_测试_二进制",   "dataType": "DISC",   "unit": "",   "group": "Group2", "min": 0,    "max": 1,         "init": False},
    {"id": 17955, "name": "A1_测试_字符串",   "dataType": "STRING", "unit": "",   "group": "Group2", "min": 0,    "max": 0,         "init": "Hello"},
    {"id": 17956, "name": "A1_测试_实数",     "dataType": "FLOAT",  "unit": "℃", "group": "Group1", "min": 0,    "max": 100,       "init": 25.5},
    {"id": 18101, "name": "Sys_CPU_Usage",   "dataType": "FLOAT",  "unit": "%",  "group": "System", "min": 0,    "max": 100,       "init": 45.2},
    {"id": 18102, "name": "Sys_Mem_Usage",   "dataType": "FLOAT",  "unit": "%",  "group": "System", "min": 0,    "max": 100,       "init": 62.8},
    {"id": 18103, "name": "Sys_Disk_Free",   "dataType": "DOUBLE", "unit": "GB", "group": "System", "min": 0,    "max": 1000,      "init": 256.5},
    {"id": 18201, "name": "Line1_Temp_In",   "dataType": "FLOAT",  "unit": "℃", "group": "Line1",  "min": -50,  "max": 150,       "init": 78.3},
    {"id": 18202, "name": "Line1_Temp_Out",  "dataType": "FLOAT",  "unit": "℃", "group": "Line1",  "min": -50,  "max": 150,       "init": 72.1},
    {"id": 18203, "name": "Line1_Pressure",  "dataType": "FLOAT",  "unit": "MPa","group": "Line1",  "min": 0,    "max": 10,        "init": 3.45},
    {"id": 18204, "name": "Line1_Flow",      "dataType": "DOUBLE", "unit": "m³/h","group": "Line1","min": 0,    "max": 500,       "init": 125.7},
    {"id": 18205, "name": "Line1_Valve",     "dataType": "DISC",   "unit": "",   "group": "Line1",  "min": 0,    "max": 1,         "init": True},
    {"id": 18206, "name": "Line1_Motor_On",  "dataType": "DISC",   "unit": "",   "group": "Line1",  "min": 0,    "max": 1,         "init": True},
    {"id": 18207, "name": "Line1_Motor_Speed","dataType": "INT32", "unit": "rpm","group": "Line1",  "min": 0,    "max": 3000,      "init": 1450},
    {"id": 18301, "name": "Line2_Temp_In",   "dataType": "FLOAT",  "unit": "℃", "group": "Line2",  "min": -50,  "max": 150,       "init": 65.2},
    {"id": 18302, "name": "Line2_Pressure",  "dataType": "FLOAT",  "unit": "MPa","group": "Line2",  "min": 0,    "max": 10,        "init": 2.87},
    {"id": 18303, "name": "Line2_Flow",      "dataType": "DOUBLE", "unit": "m³/h","group": "Line2","min": 0,    "max": 500,       "init": 98.3},
    {"id": 18401, "name": "Tank1_Level",     "dataType": "FLOAT",  "unit": "m",  "group": "Tank",   "min": 0,    "max": 10,        "init": 5.5},
    {"id": 18402, "name": "Tank1_Temp",      "dataType": "FLOAT",  "unit": "℃", "group": "Tank",   "min": -20,  "max": 100,       "init": 42.0},
]

GOOD_QUALITY = 192
BAD_QUALITY = 0


class MockScadaService(BaseScadaService):
    """
    模拟 KingSCADA 实时库
    - 维护一组变量及其实时值
    - 后台线程模拟值的变化
    - 支持批量读取和写入
    """

    def __init__(self):
        self._tags: Dict[int, dict] = {}       # tag_id → tag_meta
        self._values: Dict[int, dict] = {}     # tag_id → {value, quality, timestamp}
        self._lock = threading.Lock()
        self._running = False
        self._connected = True
        self._last_error = ""
        self._thread: Optional[threading.Thread] = None

        # 默认启动为空点表；需要演示数据时设置 SCADA_MOCK_DEMO_TAGS=true。
        if os.getenv("SCADA_MOCK_DEMO_TAGS", "false").lower() == "true":
            self._load_demo_tags()

    def _load_demo_tags(self):
        for t in _DEMO_TAGS:
            tid = t["id"]
            self._tags[tid] = {
                "id": tid,
                "name": t["name"],
                "dataType": t["dataType"],
                "description": t.get("desc", ""),
                "defaultValue": str(t["init"]),
                "unit": t.get("unit", ""),
                "group": t.get("group", ""),
                "minValue": str(t.get("min", "")),
                "maxValue": str(t.get("max", "")),
            }
            self._values[tid] = {
                "value": t["init"],
                "quality": GOOD_QUALITY,
                "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
            }

    # ── 生命周期 ──────────────────────────────────

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._simulate_loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def connect(self, config: Optional[dict] = None) -> dict:
        self._connected = True
        self._last_error = ""
        self.start()
        return {"connected": True, "message": "Mock SCADA 已就绪", "server": "Mock SCADA Server"}

    def disconnect(self) -> dict:
        self._connected = False
        return {"connected": False, "message": "Mock SCADA 已断开"}

    def test_connection(self, config: Optional[dict] = None) -> dict:
        return {"connected": True, "message": "Mock 连接测试成功", "server": "Mock SCADA Server"}

    def _simulate_loop(self):
        """后台模拟值变化"""
        while self._running:
            time.sleep(1.0)
            with self._lock:
                now = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                for tid, v in self._values.items():
                    tag = self._tags[tid]
                    dt = tag["dataType"]
                    val = v["value"]

                    # 随机波动模拟
                    if dt in ("FLOAT", "DOUBLE", "FLOAT32", "FLOAT64"):
                        if isinstance(val, (int, float)):
                            delta = random.uniform(-0.5, 0.5)
                            val = round(val + delta, 2)
                            # 限制范围
                            try:
                                mx = float(tag["maxValue"])
                                mn = float(tag["minValue"])
                                val = max(mn, min(mx, val))
                            except (ValueError, TypeError):
                                pass
                            v["value"] = val
                    elif dt == "INT32":
                        if isinstance(val, int):
                            v["value"] = val + random.choice([-1, 0, 0, 1])

                    # 随机质量异常（1% 概率）
                    if random.random() < 0.01:
                        v["quality"] = random.choice([0, 64, 128])

                    v["timestamp"] = now

    # ── Tag 管理 ──────────────────────────────────

    def get_all_tags(self) -> List[dict]:
        with self._lock:
            for tag in self._tags.values():
                self.normalize_tag_metadata(tag)
            return list(self._tags.values())

    def get_tags_by_ids(self, tag_ids: List[int]) -> List[dict]:
        with self._lock:
            return [
                {"id": tid, "tag_id": tid, "name": self._tags[tid]["name"],
                 "tag_name": self._tags[tid]["name"], "dataType": self._tags[tid]["dataType"],
                 "data_type": self._tags[tid]["dataType"], **self._tags[tid]}
                for tid in tag_ids if tid in self._tags
            ]

    def get_tag(self, tag_id: int) -> Optional[dict]:
        with self._lock:
            return self._tags.get(tag_id)

    def delete_tags(self, tag_ids: List[int]) -> int:
        count = 0
        with self._lock:
            for tid in tag_ids:
                if tid in self._tags:
                    del self._tags[tid]
                    self._values.pop(tid, None)
                    count += 1
        return count

    def get_tag_by_name(self, name: str) -> Optional[dict]:
        with self._lock:
            for tag in self._tags.values():
                if tag["name"] == name:
                    return tag
        return None

    def import_tags(self, tags: List[dict]) -> dict:
        """从 CSV 导入 tag 元数据"""
        added, updated, skipped = 0, 0, 0
        with self._lock:
            for t in tags:
                tid = int(t.get("tag_id", t.get("id", 0)))
                if tid <= 0:
                    skipped += 1
                    continue
                if tid in self._tags:
                    updated += 1
                else:
                    self._values[tid] = {
                        "value": self._parse_init(t),
                        "quality": GOOD_QUALITY,
                        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                    }
                    added += 1
                self._tags[tid] = {
                    "id": tid, "name": t.get("tag_name", t.get("name", f"Tag_{tid}")),
                    "dataType": t.get("data_type", t.get("dataType", "")),
                    "description": t.get("description", ""),
                    "defaultValue": str(t.get("default_value", t.get("defaultValue", ""))),
                    "unit": t.get("unit", ""),
                    "group": t.get("group", ""),
                    "minValue": str(t.get("min_value", t.get("minValue", ""))),
                    "maxValue": str(t.get("max_value", t.get("maxValue", ""))),
                }
                self.normalize_tag_metadata(self._tags[tid])
        return {"total": len(tags), "added": added, "updated": updated, "skipped": skipped}

    def _parse_init(self, t: dict) -> any:
        val = t.get("default_value", t.get("defaultValue", t.get("initial_value", "0")))
        dt = t.get("data_type", t.get("dataType", "")).upper()
        try:
            if dt in ("DOUBLE", "FLOAT", "FLOAT32", "FLOAT64"):
                return float(val)
            elif dt in ("INT32", "INT64", "INT8", "INT16", "UINT8", "UINT16", "UINT32", "UINT64"):
                return int(float(val))
            elif dt in ("BOOL", "DISC"):
                return str(val).lower() in ("true", "1", "yes")
        except (ValueError, TypeError):
            pass
        return val

    # ── 读取 ──────────────────────────────────────

    def read_tags(self, tag_ids: List[int]) -> List[dict]:
        results = []
        t0 = time.perf_counter()
        if not self._connected:
            return [{
                "tag_id": tid, "tag_name": f"ID={tid}", "value": None,
                "valueStr": "", "dataType": "", "quality": 0,
                "qualityText": "DISCONNECTED", "status": "failed",
                "elapsed_ms": 0, "timestamp": "", "error": "SCADA 未连接",
            } for tid in tag_ids]
        # 快照数据在锁内完成，不加锁 sleep
        snapshots = []
        with self._lock:
            for tid in tag_ids:
                tag = self._tags.get(tid)
                val = self._values.get(tid)
                snapshots.append((tid, tag, val))
        # 模拟网络延迟在锁外进行
        time.sleep(0.02)
        for tid, tag, val in snapshots:
            if tag and val:
                q = val["quality"]
                native_val = val["value"]
                results.append({
                    "tag_id": tid,
                    "tag_name": tag["name"],
                    "value": native_val,
                    "valueStr": self.format_value_for_display(native_val, tag["dataType"]),
                    "dataType": tag["dataType"],
                    "quality": q,
                    "qualityText": "GOOD" if q == GOOD_QUALITY else f"BAD(0x{q:02X})",
                    "status": "success",
                    "elapsed_ms": 0,
                    "timestamp": val["timestamp"],
                })
            else:
                results.append({
                    "tag_id": tid, "tag_name": f"ID={tid}", "value": None,
                    "valueStr": "",
                    "dataType": "", "quality": 0, "qualityText": "UNKNOWN",
                    "status": "failed", "elapsed_ms": 0,
                    "timestamp": "", "error": "Tag not found",
                })
        elapsed_ms = (time.perf_counter() - t0) * 1000
        for r in results:
            r["elapsed_ms"] = round(elapsed_ms / max(len(results), 1), 3)
        return results

    # ── 写入 ──────────────────────────────────────

    def write_tag(self, tag_id: int, value: Any) -> dict:
        t0 = time.perf_counter()
        if not self._connected:
            return {"tag_id": tag_id, "status": "failed", "error": "SCADA 未连接", "elapsed_ms": 0}
        # 类型校验和范围检查在锁内，写入也在锁内，sleep 在锁外
        with self._lock:
            tag = self._tags.get(tag_id)
            if not tag:
                return {"tag_id": tag_id, "status": "failed", "error": "Tag not found", "elapsed_ms": 0}

            # 类型校验
            dt = tag["dataType"]
            converted_value = self._convert_value(value, dt, tag)
            if converted_value.get("error"):
                return {"tag_id": tag_id, "status": "failed",
                        "error": converted_value["error"], "elapsed_ms": 0}

            final_val, was_clamped = self.clamp_value_to_limits(
                converted_value["value"], dt, tag
            )

            timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
            self._values[tag_id] = {
                "value": final_val,
                "quality": GOOD_QUALITY,
                "timestamp": timestamp,
            }
        # 模拟延迟在锁外
        time.sleep(0.03)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        return {
            "tag_id": tag_id, "tag_name": tag["name"],
            "value": final_val,
            "valueStr": self.format_value_for_display(final_val, dt),
            "requestedValue": converted_value["value"],
            "clamped": was_clamped,
            "status": "success",
            "elapsed_ms": round(elapsed_ms, 3),
            "timestamp": timestamp,
        }

    def write_tags(self, tag_value_pairs: Dict[int, Any]) -> List[dict]:
        return [self.write_tag(int(tid), value) for tid, value in tag_value_pairs.items()]

    def _convert_value(self, value: any, data_type: str, tag: dict) -> dict:
        dt = data_type.upper()
        try:
            if dt in ("DOUBLE", "FLOAT", "FLOAT32", "FLOAT64"):
                return {"value": float(value)}
            elif dt in ("INT8", "INT16", "INT32", "INT64"):
                return {"value": int(float(value))}
            elif dt in ("UINT8", "UINT16", "UINT32", "UINT64"):
                v = int(float(value))
                if v < 0:
                    return {"error": f"无符号类型不能写负数: {v}", "force": True}
                return {"value": v}
            elif dt in ("BOOL", "DISC"):
                if isinstance(value, bool):
                    return {"value": 1 if value else 0}
                if isinstance(value, str):
                    text = value.strip().lower()
                    if text in ("true", "yes", "on"):
                        return {"value": 1}
                    if text in ("false", "no", "off"):
                        return {"value": 0}
                    return {"value": float(text)}
                return {"value": float(value)}
            elif dt in ("STRING", "WSTRING"):
                return {"value": str(value)}
            else:
                return {"value": value}
        except (ValueError, TypeError) as e:
            return {"error": f"类型转换失败（{dt}）: {e}"}

    def _check_limits(self, tag: dict, value) -> Optional[str]:
        if not isinstance(value, (int, float)):
            return None
        try:
            mn = tag.get("minValue", "")
            mx = tag.get("maxValue", "")
            if mn and value < float(mn):
                return f"值 {value} 低于下限 {mn}"
            if mx and value > float(mx):
                return f"值 {value} 超出上限 {mx}"
        except (ValueError, TypeError):
            pass
        return None

    # ── 连接状态 ──────────────────────────────────

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def tag_count(self) -> int:
        return len(self._tags)

    @property
    def last_error(self) -> str:
        return self._last_error


# 全局单例
scada = MockScadaService()
scada.start()
