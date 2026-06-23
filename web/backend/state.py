"""
state.py — 共享应用状态管理

提供集中式的 history / logs / debug_requests 存储，
支持纯内存模式和 SQLite 持久化模式。
"""
import json
import logging
import os
import sqlite3
import threading
from collections import deque
from datetime import datetime

logger = logging.getLogger("scada.state")


# ── SQLite 持久化辅助 ────────────────────────────

def _json_default(obj):
    """JSON 序列化辅助：处理 bytes 等特殊类型"""
    if isinstance(obj, bytes):
        return obj.decode("utf-8", errors="replace")
    return str(obj)


class _SQLiteStore:
    """轻量级 SQLite 后端（可选启用）"""

    def __init__(self, db_path: str):
        self._db_path = db_path
        self._lock = threading.Lock()
        self._init_tables()

    def _init_tables(self):
        with self._lock, self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    time TEXT, type TEXT, target TEXT, writeValue TEXT,
                    successCount INTEGER, failCount INTEGER,
                    elapsed_ms REAL, message TEXT, detail TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    time TEXT, level TEXT, source TEXT,
                    message TEXT, detail TEXT
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS debug_requests (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    time TEXT, method TEXT, path TEXT,
                    request_params TEXT, response_body TEXT,
                    status_code INTEGER, elapsed_ms REAL
                )
            """)
            conn.commit()

    def _get_conn(self):
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def add_history(self, entry: dict):
        with self._lock, self._get_conn() as conn:
            conn.execute(
                "INSERT INTO history (time,type,target,writeValue,successCount,failCount,elapsed_ms,message,detail) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (entry.get("time", ""), entry.get("type", ""), entry.get("target", ""),
                 entry.get("writeValue", ""), entry.get("successCount", 0), entry.get("failCount", 0),
                 entry.get("elapsed_ms", 0), entry.get("message", ""), entry.get("detail", ""))
            )
            conn.commit()

    def add_log(self, entry: dict):
        with self._lock, self._get_conn() as conn:
            conn.execute(
                "INSERT INTO logs (time,level,source,message,detail) VALUES (?,?,?,?,?)",
                (entry["time"], entry["level"], entry["source"], entry["message"], entry.get("detail", ""))
            )
            conn.commit()

    def add_debug(self, entry: dict):
        with self._lock, self._get_conn() as conn:
            conn.execute(
                "INSERT INTO debug_requests (time,method,path,request_params,response_body,status_code,elapsed_ms) "
                "VALUES (?,?,?,?,?,?,?)",
                (entry["time"], entry.get("method", ""), entry.get("path", ""),
                 json.dumps(entry.get("request_params", {}), default=_json_default),
                 json.dumps(entry.get("response_body", {}), default=_json_default),
                 entry.get("status_code", 0), entry.get("elapsed_ms", 0))
            )
            conn.commit()

    def get_history(self, limit: int = 100, offset: int = 0) -> list:
        with self._lock, self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM history ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_logs(self, limit: int = 1000, offset: int = 0,
                 level: str = "", keyword: str = "",
                 source: str = "") -> list:
        with self._lock, self._get_conn() as conn:
            where = []
            params = []
            if level:
                where.append("level=?")
                params.append(level.upper())
            if source:
                where.append("source=?")
                params.append(source)
            if keyword:
                where.append("(message LIKE ? OR detail LIKE ?)")
                needle = f"%{keyword}%"
                params.extend([needle, needle])
            sql = "SELECT * FROM logs"
            if where:
                sql += " WHERE " + " AND ".join(where)
            sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_debug(self, limit: int = 200, offset: int = 0) -> list:
        with self._lock, self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM debug_requests ORDER BY id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                for key in ("request_params", "response_body"):
                    try:
                        item[key] = json.loads(item.get(key) or "{}")
                    except (TypeError, json.JSONDecodeError):
                        item[key] = {}
                result.append(item)
            return result

    def clear_history(self):
        with self._lock, self._get_conn() as conn:
            conn.execute("DELETE FROM history")
            conn.commit()

    def clear_logs(self):
        with self._lock, self._get_conn() as conn:
            conn.execute("DELETE FROM logs")
            conn.commit()

    def clear_debug(self):
        with self._lock, self._get_conn() as conn:
            conn.execute("DELETE FROM debug_requests")
            conn.commit()

    def count_history(self) -> int:
        with self._lock, self._get_conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM history").fetchone()[0]

    def count_logs(self, level: str = "", keyword: str = "", source: str = "") -> int:
        with self._lock, self._get_conn() as conn:
            where = []
            params = []
            if level:
                where.append("level=?")
                params.append(level.upper())
            if source:
                where.append("source=?")
                params.append(source)
            if keyword:
                where.append("(message LIKE ? OR detail LIKE ?)")
                needle = f"%{keyword}%"
                params.extend([needle, needle])
            sql = "SELECT COUNT(*) FROM logs"
            if where:
                sql += " WHERE " + " AND ".join(where)
            return conn.execute(sql, params).fetchone()[0]

    def count_debug(self) -> int:
        with self._lock, self._get_conn() as conn:
            return conn.execute("SELECT COUNT(*) FROM debug_requests").fetchone()[0]


# ── 应用状态 ──────────────────────────────────────

class AppState:
    """
    集中式应用状态管理器

    模式：
      - 默认：内存 deque（行为与之前一致）
      - 设置 DB_PATH 环境变量后自动启用 SQLite 持久化

    用法：
      >>> from state import state
      >>> state.add_history({"type": "写入", "target": "ID=17952", ...})
      >>> state.get_history(limit=5)
    """

    def __init__(self):
        self._lock = threading.Lock()

        # 内存存储（作为热数据缓存 + SQLite 未启用时的主存储）
        self._history = deque(maxlen=100)
        self._logs = deque(maxlen=1000)
        self._debug_requests = deque(maxlen=200)

        # 计数器
        self._history_counter = 0
        self._log_counter = 0
        self._debug_counter = 0

        # SQLite（可选）
        self._sqlite: _SQLiteStore | None = None
        db_path = os.getenv("SCADA_DB_PATH", "")
        if db_path:
            try:
                self._sqlite = _SQLiteStore(db_path)
            except Exception as e:
                logger.exception("SQLite 初始化失败 (%s): %s", db_path, e)

    # ── 历史记录 ──────────────────────────────────

    def add_history(self, entry: dict):
        with self._lock:
            self._history_counter += 1
            entry["id"] = self._history_counter
            if "time" not in entry:
                entry["time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._history.appendleft(entry)
            if self._sqlite:
                try:
                    self._sqlite.add_history(entry)
                except Exception as e:
                    logger.exception("SQLite add_history 失败: %s", e)

    def get_history(self, limit: int = 100, offset: int = 0) -> tuple[list, int]:
        with self._lock:
            if self._sqlite:
                try:
                    items = self._sqlite.get_history(limit, offset)
                    total = self._sqlite.count_history()
                    return items, total
                except Exception as e:
                    logger.exception("SQLite get_history 失败: %s", e)
            items = list(self._history)[offset:offset + limit]
            return items, len(self._history)

    def clear_history(self):
        with self._lock:
            self._history.clear()
            if self._sqlite:
                try:
                    self._sqlite.clear_history()
                except Exception as e:
                    logger.exception("SQLite clear_history 失败: %s", e)

    # ── 日志 ──────────────────────────────────────

    def add_log(self, level: str, source: str, message: str, detail: str = ""):
        with self._lock:
            self._log_counter += 1
            entry = {
                "id": self._log_counter,
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                "level": level.upper(),
                "source": source,
                "message": message,
                "detail": detail,
            }
            self._logs.appendleft(entry)
            if self._sqlite:
                try:
                    self._sqlite.add_log(entry)
                except Exception as e:
                    logger.exception("SQLite add_log 失败: %s", e)
    def get_logs(self, limit: int = 1000, offset: int = 0,
                 level: str = "", keyword: str = "",
                 source: str = "") -> tuple[list, int]:
        with self._lock:
            if self._sqlite:
                try:
                    items = self._sqlite.get_logs(limit, offset, level, keyword, source)
                    total = self._sqlite.count_logs(level, keyword, source)
                    return items, total
                except Exception as e:
                    logger.exception("SQLite get_logs 失败: %s", e)
            items = list(self._logs)
            # 内存过滤
            if level:
                items = [e for e in items if e["level"] == level.upper()]
            if keyword:
                items = [e for e in items if keyword.lower() in e.get("message", "").lower()]
            if source:
                items = [e for e in items if e.get("source") == source]
            total = len(items)
            return items[offset:offset + limit], total

    def clear_logs(self):
        with self._lock:
            self._logs.clear()
            if self._sqlite:
                try:
                    self._sqlite.clear_logs()
                except Exception as e:
                    logger.exception("SQLite clear_logs 失败: %s", e)
    # ── 调试请求 ──────────────────────────────────

    def add_debug(self, entry: dict):
        with self._lock:
            self._debug_counter += 1
            entry["id"] = self._debug_counter
            if "time" not in entry:
                entry["time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
            self._debug_requests.appendleft(entry)
            if self._sqlite:
                try:
                    self._sqlite.add_debug(entry)
                except Exception as e:
                    logger.exception("SQLite add_debug 失败: %s", e)

    def get_debug(self, limit: int = 200) -> tuple[list, int]:
        with self._lock:
            if self._sqlite:
                try:
                    items = self._sqlite.get_debug(limit)
                    total = self._sqlite.count_debug()
                    return items, total
                except Exception as e:
                    logger.exception("SQLite get_debug 失败: %s", e)
            items = list(self._debug_requests)[:limit]
            return items, len(self._debug_requests)

    def clear_debug(self):
        with self._lock:
            self._debug_requests.clear()
            if self._sqlite:
                try:
                    self._sqlite.clear_debug()
                except Exception as e:
                    logger.exception("SQLite clear_debug 失败: %s", e)
    # ── 统计 ──────────────────────────────────────

    @property
    def history_count(self) -> int:
        return len(self._history)

    @property
    def log_count(self) -> int:
        return len(self._logs)

    @property
    def debug_count(self) -> int:
        return len(self._debug_requests)


# 全局单例
state = AppState()
