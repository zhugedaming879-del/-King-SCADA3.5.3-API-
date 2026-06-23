"""
web/backend/services/real_scada.py — 真实 KingSCADA 服务适配器

将 KingScadaClient 包装为 Web API 预期接口，替代 mock_scada.py。
"""
import sys
import os
import time
import threading
import logging
import socket
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

logger = logging.getLogger("scada.real")

# 确保能导入 kingscada
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))

from kingscada import KingScadaClient
from config import SCADA_CONFIG
from tag_loader import parse_csv_metadata
from .base import BaseScadaService

GOOD_QUALITY = 192
DT_NAMES = {1: "BOOL", 2: "INT8", 3: "UINT8", 4: "INT16", 5: "UINT16",
            6: "INT32", 7: "UINT32", 8: "INT64", 9: "UINT64",
            10: "FLOAT32", 11: "DOUBLE", 12: "STRING", 13: "WSTRING"}


def _sdk_error_hint(message: str) -> str:
    """把 SDK 裸返回码补充为便于排查的说明。"""
    if "WinError 193" in (message or ""):
        return (
            f"{message}。这通常表示 Python 位数与 kxTVAPI.dll 位数不一致，"
            "例如 64 位 Python 加载 32 位 DLL。请使用与 DLL 匹配的 32/64 位 Python。"
        )
    match = re.search(r"ret=(\d+)", message or "")
    if not match:
        return message
    ret = int(match.group(1))
    return (
        f"{message} (hex=0x{ret:08X})。"
        "常见原因：服务器 IP/端口不可达、KingSCADA 实时库服务未启动、"
        "用户名或密码不正确、当前用户无实时库访问权限、协议类型不匹配。"
    )


class RealScadaService(BaseScadaService):
    """真实 KingSCADA 连接服务"""

    def __init__(self):
        self._client: Optional[KingScadaClient] = None
        self._config = dict(SCADA_CONFIG)
        self._env_password = self._config.get("password", "")
        self._tags: Dict[int, dict] = {}  # {tag_id: {id,name,dataType,description,unit,group,minValue,maxValue}}
        self._lock = threading.Lock()
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="scada-dll")
        self._connected = False
        self._last_error = ""
        self._dll_available = os.path.exists(self._config["dll_path"])

    def _merged_config(self, config: Optional[dict] = None) -> dict:
        """合并前端传入配置与环境变量配置"""
        merged = dict(self._config)
        if config:
            for key in ("dll_path", "server", "port", "user", "password", "network_timeout", "protocol"):
                value = config.get(key)
                if key == "password" and isinstance(value, str) and not value.strip():
                    continue
                if value not in (None, ""):
                    merged[key] = value
            # 前端旧字段兼容
            if config.get("pwd") and not str(config.get("password", "")).strip():
                merged["password"] = config["pwd"]
        return merged

    def _validate_web_password(self, config: Optional[dict]) -> Optional[dict]:
        """连接/测试必须由网页端提交与 .env 一致的 32 位密码。"""
        submitted = ""
        if config:
            submitted = str(config.get("password") or config.get("pwd") or "").strip()
        expected = str(self._env_password or "").strip()
        if len(submitted) != 32:
            return {
                "connected": False,
                "message": "请输入 32 位连接密码",
                "server": self._config.get("server", ""),
                "passwordEmpty": not bool(submitted),
                "passwordInvalid": True,
                "clearPassword": True,
            }
        if not expected or submitted != expected:
            return {
                "connected": False,
                "message": "连接密码错误",
                "server": self._config.get("server", ""),
                "passwordEmpty": False,
                "passwordInvalid": True,
                "clearPassword": True,
            }
        return None

    def _tcp_check(self, cfg: dict) -> dict:
        """连接 DLL 前先检查 TCP 端口是否可达。"""
        host = cfg.get("server", "")
        try:
            port = int(cfg.get("port", 0))
        except (TypeError, ValueError):
            return {"ok": False, "message": f"端口格式错误: {cfg.get('port')}"}
        timeout_ms = int(cfg.get("network_timeout", 5000) or 5000)
        timeout = max(1.0, min(timeout_ms / 1000.0, 10.0))
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return {"ok": True, "message": f"TCP {host}:{port} 可达"}
        except OSError as e:
            return {
                "ok": False,
                "message": f"TCP 无法连接 {host}:{port}（{e}）。请先确认服务器 IP、端口、防火墙和网络连通性。",
            }

    def _ensure_connected(self):
        """确保已连接"""
        if self._client and self._connected and self._client.is_connected():
            return
        if not self._dll_available:
            raise RuntimeError(f"SCADA DLL 不可用: {self._config['dll_path']}")
        result = self.connect()
        if not result.get("connected"):
            raise RuntimeError(result.get("message", "无法连接到 KingSCADA 服务器"))

    def connect(self, config: Optional[dict] = None) -> dict:
        password_error = self._validate_web_password(config)
        if password_error:
            self._connected = False
            self._last_error = password_error["message"]
            return password_error
        cfg = self._merged_config(config)
        self._dll_available = os.path.exists(cfg["dll_path"])
        if not self._dll_available:
            self._last_error = f"SCADA DLL 不可用: {cfg['dll_path']}"
            self._connected = False
            return {"connected": False, "message": self._last_error, "server": cfg.get("server", "")}
        tcp = self._tcp_check(cfg)
        if not tcp["ok"]:
            self._last_error = tcp["message"]
            self._connected = False
            return {"connected": False, "message": tcp["message"], "server": cfg.get("server", ""),
                    "tcpReachable": False, "passwordEmpty": not bool(cfg.get("password"))}
        with self._lock:
            try:
                if self._client and self._client.is_connected():
                    self._connected = True
                    self._last_error = ""
                    return {"connected": True, "message": "KingSCADA 已连接", "server": cfg.get("server", "")}
                if self._client:
                    try:
                        self._client.disconnect()
                    except Exception:
                        pass
                self._config = cfg
                self._client = KingScadaClient(**cfg)
                self._client.connect()
                self._connected = self._client.is_connected(use_cache=False)
                self._last_error = "" if self._connected else "连接建立后状态检查失败"
            except Exception as e:
                self._connected = False
                self._last_error = _sdk_error_hint(str(e))
        return {
            "connected": self._connected,
            "message": "KingSCADA 连接成功" if self._connected else self._last_error,
            "server": cfg.get("server", ""),
            "tcpReachable": True,
            "passwordEmpty": not bool(cfg.get("password")),
        }

    def disconnect(self) -> dict:
        with self._lock:
            try:
                if self._client:
                    self._client.disconnect()
            except Exception as e:
                self._last_error = str(e)
                self._connected = False
                return {"connected": False, "message": f"断开连接异常: {e}"}
            self._connected = False
        return {"connected": False, "message": "KingSCADA 已断开"}

    def test_connection(self, config: Optional[dict] = None) -> dict:
        password_error = self._validate_web_password(config)
        if password_error:
            return password_error
        cfg = self._merged_config(config)
        if not os.path.exists(cfg["dll_path"]):
            return {"connected": False, "message": f"SCADA DLL 不可用: {cfg['dll_path']}", "server": cfg.get("server", "")}
        tcp = self._tcp_check(cfg)
        if not tcp["ok"]:
            return {"connected": False, "message": tcp["message"], "server": cfg.get("server", ""),
                    "tcpReachable": False, "passwordEmpty": not bool(cfg.get("password"))}
        temp_client = None
        try:
            temp_client = KingScadaClient(**cfg)
            temp_client.connect()
            ok = temp_client.is_connected(use_cache=False)
            return {
                "connected": ok,
                "message": "KingSCADA 连接测试成功" if ok else "连接测试失败",
                "server": cfg.get("server", ""),
            }
        except Exception as e:
            return {"connected": False, "message": _sdk_error_hint(str(e)), "server": cfg.get("server", ""),
                    "tcpReachable": True, "passwordEmpty": not bool(cfg.get("password"))}
        finally:
            if temp_client:
                try:
                    temp_client.disconnect()
                except Exception:
                    pass

    @property
    def connected(self) -> bool:
        if not self._client:
            return False
        try:
            self._connected = self._client.is_connected()
            return self._connected
        except Exception as e:
            self._last_error = str(e)
            self._connected = False
            return False

    @property
    def tag_count(self) -> int:
        return len(self._tags)

    @property
    def dll_available(self) -> bool:
        self._dll_available = os.path.exists(self._config["dll_path"])
        if not self._dll_available:
            self._last_error = f"SCADA DLL 不可用: {self._config['dll_path']}"
        return self._dll_available

    @property
    def last_error(self) -> str:
        return self._last_error

    # ── Tag 管理 ──────────────────────────────────

    def get_all_tags(self) -> List[dict]:
        with self._lock:
            for tag in self._tags.values():
                self.normalize_tag_metadata(tag)
            return list(self._tags.values())

    def get_tag(self, tag_id: int) -> Optional[dict]:
        with self._lock:
            return self._tags.get(tag_id)

    def get_tag_by_name(self, name: str) -> Optional[dict]:
        with self._lock:
            for t in self._tags.values():
                if t["name"] == name:
                    return t
        return None

    def delete_tags(self, tag_ids: List[int]) -> int:
        count = 0
        with self._lock:
            for tid in tag_ids:
                tid = int(tid)
                if tid in self._tags:
                    del self._tags[tid]
                    count += 1
        return count

    def import_tags(self, tags: List[dict]) -> dict:
        """导入 CSV 解析的 tag 元数据（不调 DLL，纯内存）"""
        added, updated = 0, 0
        with self._lock:
            for t in tags:
                tid = int(t.get("tag_id", t.get("id", 0)))
                if tid <= 0:
                    continue
                if tid in self._tags:
                    updated += 1
                else:
                    added += 1
                self._tags[tid] = {
                    "id": tid,
                    "name": t.get("tag_name", t.get("name", f"Tag_{tid}")),
                    "dataType": t.get("data_type", t.get("dataType", "")),
                    "description": t.get("description", ""),
                    "defaultValue": str(t.get("default_value", t.get("defaultValue", ""))),
                    "unit": t.get("unit", ""),
                    "group": t.get("group", ""),
                    "minValue": str(t.get("min_value", t.get("minValue", ""))),
                    "maxValue": str(t.get("max_value", t.get("maxValue", ""))),
                }
                self.normalize_tag_metadata(self._tags[tid])
        return {"total": len(tags), "added": added, "updated": updated, "skipped": len(tags) - added - updated}

    # ── 读取 ──────────────────────────────────────

    # 读写超时 (秒)
    _READ_TIMEOUT = 30.0
    _WRITE_TIMEOUT = 30.0

    def _call_with_timeout(self, timeout: float, fn, *args, **kwargs):
        """在独立线程中执行 DLL 调用，超时抛出 TimeoutError"""
        future = self._executor.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=timeout)
        except FutureTimeoutError:
            future.cancel()
            logger.error("DLL 调用超时 (%.1fs)", timeout)
            raise TimeoutError(f"SCADA 操作超时 ({timeout}s)")

    def read_tags(self, tag_ids: List[int]) -> List[dict]:
        """批量读取 — 调用真实 DLL（带超时保护）"""
        results = []
        if not tag_ids:
            return results

        self._ensure_connected()
        t0 = time.perf_counter()
        try:
            raw = self._call_with_timeout(
                self._READ_TIMEOUT,
                self._client.read_tags_by_id, tag_ids,
                **{"on_error": "skip"}
            )
            elapsed = (time.perf_counter() - t0) * 1000
            per_item = round(elapsed / max(len(tag_ids), 1), 3)
            for r in raw:
                tid = r["tag_id"]
                tag = self._tags.get(tid, {})
                q = r.get("quality", 0)
                dt = r.get("datatype", 0)
                native_val = r["value"]
                data_type = tag.get("dataType", DT_NAMES.get(dt, ""))
                results.append({
                    "tag_id": tid,
                    "tag_name": tag.get("name", r.get("tag_name", f"ID={tid}")),
                    "value": native_val if native_val is not None else None,
                    "valueStr": self.format_value_for_display(native_val, data_type),
                    "dataType": data_type,
                    "quality": q,
                    "qualityText": "GOOD" if q == GOOD_QUALITY else f"BAD(0x{q:02X})",
                    "status": "success" if r.get("error", 0) == 0 else "failed",
                    "elapsed_ms": per_item,
                    "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                    "error": r.get("error", 0),
                })
        except Exception as e:
            self._last_error = str(e)
            elapsed = (time.perf_counter() - t0) * 1000
            for tid in tag_ids:
                results.append({
                    "tag_id": tid, "tag_name": f"ID={tid}", "value": None,
                    "dataType": "", "quality": 0, "qualityText": "ERROR",
                    "status": "failed", "elapsed_ms": round(elapsed / max(len(tag_ids), 1), 3),
                    "timestamp": "", "error": str(e),
                })
        return results

    # ── 写入 ──────────────────────────────────────

    # 数据类型名 → DLL 类型常量映射
    _DT_MAP = {
        "BOOL":   1,   # KDB_VALUE_TYPE_BOOL
        "INT8":   2,   "UINT8":  3,
        "INT16":  4,   "UINT16": 5,
        "INT32":  6,   "UINT32": 7,
        "INT64":  8,   "UINT64": 9,
        "FLOAT":  10,  "FLOAT32": 10,   # ← FLOAT/FLOAT32 → r4Val
        "DOUBLE": 11,  "FLOAT64": 11,   # ← DOUBLE        → r8Val
        "STRING": 12,  "WSTRING": 13,
        "DISC":   1,   # 离散量 → BOOL
    }

    _STRING_DT_NAMES = {12: "STRING", 13: "WSTRING"}

    def _is_string_type(self, dt: str) -> bool:
        return (dt or "").upper() in ("STRING", "WSTRING")

    def _string_write_types(self, dt: str) -> List[int]:
        primary = self._DT_MAP.get((dt or "").upper())
        candidates = []
        if primary in (12, 13):
            candidates.append(primary)
        # KingSCADA MEM_STRING variables may report STRING in metadata but
        # accept only the wide-string value field through the DLL.
        for fallback in (13, 12):
            if fallback not in candidates:
                candidates.append(fallback)
        return candidates

    def _normalize_string_value(self, value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, bytes):
            for encoding in ("utf-8", "gbk", "mbcs"):
                try:
                    return value.decode(encoding)
                except (UnicodeDecodeError, LookupError):
                    continue
            return value.decode("utf-8", errors="replace")
        return str(value)

    def _read_back_value(self, tag_id: int) -> Any:
        raw = self._call_with_timeout(
            self._READ_TIMEOUT,
            self._client.read_tag_by_id, tag_id
        )
        return raw.get("value")

    def _read_back_string_matches(self, tag_id: int, expected: str) -> tuple:
        last_value = None
        expected_text = self._normalize_string_value(expected)
        for _ in range(3):
            last_value = self._read_back_value(tag_id)
            actual_text = self._normalize_string_value(last_value)
            if actual_text == expected_text:
                return True, actual_text
            time.sleep(0.05)
        return False, self._normalize_string_value(last_value)

    def _write_string_with_verify(self, tag_id: int, value: str, dt: str) -> dict:
        errors = []
        for dt_const in self._string_write_types(dt):
            dt_name = self._STRING_DT_NAMES.get(dt_const, str(dt_const))
            try:
                self._call_with_timeout(
                    self._WRITE_TIMEOUT,
                    self._client.write_tag_by_id_ex, tag_id, value, dt_const
                )
                matched, actual = self._read_back_string_matches(tag_id, value)
                if matched:
                    return {"ok": True, "writeDataType": dt_name, "actual": actual}
                errors.append(f"{dt_name} 写入后读回为 {actual!r}")
            except Exception as e:
                errors.append(f"{dt_name} 写入异常: {e}")
        return {"ok": False, "error": "；".join(errors) or "字符串写入校验失败"}

    def write_tag(self, tag_id: int, value: Any) -> dict:
        """单个写入 — 调用真实 DLL（带超时保护），按变量实际数据类型写入正确的 union 字段"""
        self._ensure_connected()
        t0 = time.perf_counter()
        tag = self._tags.get(tag_id, {})
        try:
            dt = tag.get("dataType", "")
            converted = self._convert(value, dt, tag)
            if converted.get("error"):
                return {"tag_id": tag_id, "status": "failed", "error": converted["error"], "elapsed_ms": 0}

            requested_val = converted["value"]
            final_val, was_clamped = self.clamp_value_to_limits(requested_val, dt, tag)
            dt_const = self._DT_MAP.get(dt.upper())

            if self._is_string_type(dt):
                verify = self._write_string_with_verify(tag_id, final_val, dt)
                if not verify.get("ok"):
                    elapsed = (time.perf_counter() - t0) * 1000
                    return {
                        "tag_id": tag_id,
                        "tag_name": tag.get("name", f"ID={tag_id}"),
                        "value": final_val,
                        "valueStr": self.format_value_for_display(final_val, dt),
                        "status": "failed",
                        "error": verify.get("error", "字符串写入校验失败"),
                        "elapsed_ms": round(elapsed, 3),
                        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                    }
            elif dt_const is not None:
                # 用显式类型写入，确保 float → r4Val (FLOAT32) 而非默认 r8Val (FLOAT64)
                self._call_with_timeout(
                    self._WRITE_TIMEOUT,
                    self._client.write_tag_by_id_ex, tag_id, final_val, dt_const
                )
            else:
                # 未知类型 fallback 到自动推断
                self._call_with_timeout(
                    self._WRITE_TIMEOUT,
                    self._client.write_tag_by_id, tag_id, final_val
                )

            elapsed = (time.perf_counter() - t0) * 1000
            return {
                "tag_id": tag_id,
                "tag_name": tag.get("name", f"ID={tag_id}"),
                "value": final_val,
                "valueStr": self.format_value_for_display(final_val, dt),
                "requestedValue": requested_val,
                "clamped": was_clamped,
                "status": "success",
                "elapsed_ms": round(elapsed, 3),
                "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                "writeDataType": verify.get("writeDataType") if self._is_string_type(dt) else None,
            }
        except Exception as e:
            self._last_error = str(e)
            elapsed = (time.perf_counter() - t0) * 1000
            return {"tag_id": tag_id, "status": "failed", "error": str(e), "elapsed_ms": round(elapsed, 3)}

    def write_tags(self, tag_value_pairs: Dict[int, Any]) -> List[dict]:
        """批量写入真实 SCADA，优先使用底层批量接口"""
        if not tag_value_pairs:
            return []
        self._ensure_connected()
        t0 = time.perf_counter()
        items = []
        results: List[dict] = []
        for tid, value in tag_value_pairs.items():
            tag = self._tags.get(int(tid), {})
            if self._is_string_type(tag.get("dataType", "")):
                results.append(self.write_tag(int(tid), value))
                continue
            converted = self._convert(value, tag.get("dataType", ""), tag)
            if converted.get("error"):
                results.append({
                    "tag_id": int(tid), "tag_name": tag.get("name", f"ID={tid}"),
                    "status": "failed", "error": converted["error"], "elapsed_ms": 0,
                    "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                })
                continue
            dt = tag.get("dataType", "") or ""
            final_val, was_clamped = self.clamp_value_to_limits(converted["value"], dt, tag)
            dt_const = self._DT_MAP.get(dt.upper())
            items.append((int(tid), final_val, dt_const, tag, converted["value"], was_clamped))

        if items:
            try:
                payload = [(tid, val, dt_const) for tid, val, dt_const, _, _, _ in items]
                errors = self._call_with_timeout(
                    self._WRITE_TIMEOUT,
                    self._client.write_tags_by_id_ex, payload,
                    **{"on_error": "skip"}
                )
                failed = {tid: err for tid, err in errors}
                elapsed = (time.perf_counter() - t0) * 1000
                per_item = round(elapsed / max(len(items), 1), 3)
                for tid, val, _, tag, requested_val, was_clamped in items:
                    result_data_type = tag.get("dataType", "")
                    if tid in failed:
                        results.append({
                            "tag_id": tid, "tag_name": tag.get("name", f"ID={tid}"),
                            "value": val, "valueStr": self.format_value_for_display(val, result_data_type), "requestedValue": requested_val,
                            "clamped": was_clamped, "status": "failed",
                            "error": f"WriteTag error={failed[tid]}",
                            "elapsed_ms": per_item,
                            "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                        })
                    else:
                        results.append({
                            "tag_id": tid, "tag_name": tag.get("name", f"ID={tid}"),
                            "value": val, "valueStr": self.format_value_for_display(val, result_data_type), "requestedValue": requested_val,
                            "clamped": was_clamped, "status": "success",
                            "elapsed_ms": per_item,
                            "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
                        })
            except Exception as e:
                self._last_error = str(e)
                elapsed = (time.perf_counter() - t0) * 1000
                for tid, val, _, tag, requested_val, was_clamped in items:
                    result_data_type = tag.get("dataType", "")
                    results.append({
                        "tag_id": tid, "tag_name": tag.get("name", f"ID={tid}"),
                        "value": val, "valueStr": self.format_value_for_display(val, result_data_type), "requestedValue": requested_val,
                        "clamped": was_clamped, "status": "failed",
                        "error": str(e), "elapsed_ms": round(elapsed / max(len(items), 1), 3),
                        "timestamp": "",
                    })
        return results

    def _convert(self, value, dt: str, tag: dict) -> dict:
        dt = dt.upper() if dt else ""
        try:
            if dt in ("DOUBLE", "FLOAT", "FLOAT32", "FLOAT64"):
                return {"value": float(value)}
            elif dt in ("INT8", "INT16", "INT32", "INT64", "UINT8", "UINT16", "UINT32", "UINT64"):
                return {"value": int(float(value))}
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
                # 无元数据时默认尝试 float → int → str
                try:
                    return {"value": float(value)}
                except (ValueError, TypeError):
                    try:
                        return {"value": int(value)}
                    except (ValueError, TypeError):
                        return {"value": str(value)}
        except (ValueError, TypeError) as e:
            return {"error": f"类型转换失败（{dt}）: {e}"}


# ── TagInfo → dict 转换 ─────────────────────────

def _taginfo_to_dict(tag) -> dict:
    """将 tag_loader.TagInfo 转换为 import_tags 兼容的 dict 格式"""
    return {
        "tag_id": tag.tag_id,
        "tag_name": tag.tag_name,
        "data_type": tag.data_type,
        "description": tag.description,
        "default_value": tag.default_value,
        "unit": tag.unit,
        "group": tag.group,
        "min_value": tag.min_value,
        "max_value": tag.max_value,
    }


# 全局单例
scada = RealScadaService()

# 默认启动为空点表；需要演示数据时再显式打开自动加载。
_csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "..", "tags.csv")
if os.getenv("SCADA_AUTO_LOAD_TAGS", "false").lower() == "true" and os.path.exists(_csv_path):
    try:
        rows = [_taginfo_to_dict(t) for t in parse_csv_metadata(_csv_path)]
        if rows:
            scada.import_tags(rows)
            print(f"[RealSCADA] 预加载 {len(rows)} 个 tag 元数据")
    except Exception as e:
        print(f"[RealSCADA] 预加载失败: {e}")
