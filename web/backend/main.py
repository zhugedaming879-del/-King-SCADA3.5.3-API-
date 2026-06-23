"""
web/backend/main.py — KingSCADA Web API

纯 Python 标准库实现 (http.server + json)，零外部依赖。
启动后同时提供 API + 前端静态文件服务。

启动方式:
    python web/backend/main.py
    python -m web.backend.main
"""
import sys
import os

# 确保 kingscada 路径可用
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import json
import logging
import time
import tempfile
import traceback
import urllib.parse
from datetime import datetime
from http.server import HTTPServer, ThreadingHTTPServer, SimpleHTTPRequestHandler

from tag_loader import parse_csv_metadata
from web.backend.state import state
from web.backend.exceptions import HTTPError
from web.backend.handlers import dispatch, match
from web.backend.config import (
    SERVER_HOST,
    SERVER_PORT,
    CORS_ORIGINS,
    READ_ONLY_MODE,
    SCADA_MODE,
    DEBUG_API,
)

# ── 结构化日志 ────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)-5s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("scada")

# ── SCADA 服务：按 SCADA_MODE 选择，auto 优先真实 DLL ─────

_use_mock = False
scada = None
_service_mode = "unknown"
_service_requested_mode = SCADA_MODE
_service_last_error = ""


def _load_mock(reason=""):
    global scada, _use_mock, _service_mode, _service_last_error
    try:
        from web.backend.services.mock_scada import scada as mock_scada
    except ImportError:
        from services.mock_scada import scada as mock_scada
    scada = mock_scada
    _use_mock = True
    _service_mode = "mock"
    _service_last_error = reason
    logger.info("Mock 模式 — %s 个模拟变量", scada.tag_count)


def _load_real():
    global scada, _use_mock, _service_mode, _service_last_error
    from web.backend.services.real_scada import scada as real_scada
    scada = real_scada
    _use_mock = False
    _service_mode = "real"
    _service_last_error = ""
    if scada.dll_available:
        logger.info("真实 DLL 就绪，等待连接 — %s 个 tag", scada.tag_count)
    else:
        logger.warning("真实模式已选择，但 DLL 不可用: %s", scada.last_error or "检查 SCADA_DLL_PATH")


if SCADA_MODE == "mock":
    _load_mock("")
else:
    try:
        _load_real()
        if SCADA_MODE == "auto" and not scada.dll_available:
            reason = scada.last_error or "真实 SCADA DLL 不可用，auto 模式回退 Mock"
            logger.warning("%s", reason)
            _load_mock(reason)
    except Exception as e:
        _service_last_error = str(e)
        if SCADA_MODE == "real":
            logger.exception("真实模式加载失败，服务回退 Mock 以保持 Web 可访问: %s", e)
        else:
            logger.warning("真实模式加载失败: %s，回退 Mock 模式", e)
        _load_mock(_service_last_error)

if scada is None:
    _load_mock("未能初始化真实服务")

# ── 配置 ────────────────────────────────────────

SERVER_HOST = SERVER_HOST  # 从 config 导入
SERVER_PORT = SERVER_PORT
_FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "frontend")
)

# CORS 和只读模式从统一配置获取
_CORS_ORIGIN = CORS_ORIGINS
_READ_ONLY = READ_ONLY_MODE


def service_info():
    """统一返回当前 SCADA 服务状态，供连接/健康接口和前端使用"""
    return {
        "mode": _service_mode,
        "requestedMode": _service_requested_mode,
        "usingMock": _use_mock,
        "mock": _use_mock,
        "connected": bool(scada.connected),
        "dllAvailable": bool(getattr(scada, "dll_available", True)),
        "tagCount": int(scada.tag_count),
        "lastError": getattr(scada, "last_error", "") or _service_last_error,
        "readOnly": _READ_ONLY,
    }

# ── 响应辅助 ────────────────────────────────────


def json_response(handler, data, status=200):
    body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Access-Control-Allow-Origin", _CORS_ORIGIN)
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def html_response(handler, html):
    body = html.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def file_response(handler, path, content_type):
    if not os.path.exists(path):
        handler.send_error(404)
        return
    with open(path, "rb") as f:
        body = f.read()
    handler.send_response(200)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _frontend_file_path(path):
    """Return a normalized frontend path, or None when the URL escapes it."""
    rel = urllib.parse.unquote(path).lstrip("/\\")
    candidate = os.path.abspath(os.path.normpath(os.path.join(_FRONTEND_DIR, rel)))
    try:
        common = os.path.commonpath([_FRONTEND_DIR, candidate])
    except ValueError:
        return None
    if common != _FRONTEND_DIR:
        return None
    return candidate


def csv_response(handler, text, filename="export.csv"):
    body = ("﻿" + text).encode("utf-8-sig", errors="replace")
    handler.send_response(200)
    handler.send_header("Content-Type", "text/csv; charset=utf-8-sig")
    handler.send_header("Content-Disposition", f'attachment; filename="{filename}"')
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


# ── 请求解析 ────────────────────────────────────


def parse_body(handler):
    length = int(handler.headers.get("Content-Length", 0))
    if length == 0:
        return {}
    raw = handler.rfile.read(length)
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw.decode("utf-8", errors="replace")}


def parse_query(handler):
    parsed = urllib.parse.urlparse(handler.path)
    return dict(urllib.parse.parse_qsl(parsed.query))


# ═══════════════════════════════════════════════════
#  API 路由分发
# ═══════════════════════════════════════════════════


def handle_api(handler, method, path, query, body):
    """API 请求入口"""
    t0 = time.perf_counter()

    if path.startswith("/api/debug/") and not DEBUG_API:
        return json_response(handler, {
            "detail": "Debug API is disabled",
            "status": "error",
            "code": "DEBUG_DISABLED",
        }, 404)

    # 只读模式检查
    if _READ_ONLY and method in ("POST", "PUT", "DELETE"):
        return json_response(handler,
                             {"detail": "服务器处于只读模式", "status": "error"}, 403)

    result = None
    status = 200

    try:
        result = dispatch(method, path, query, body, handler)
        if result is None:
            # dispatch 返回 None → 路由已自行写入响应（如 CSV 下载）
            return
    except HTTPError as e:
        result = {"detail": e.message, "status": "error", "code": e.code}
        if e.detail:
            result["detail_data"] = e.detail
        status = e.status
        state.add_log("ERROR", "API请求", f"{method} {path} → {status} [{e.code}]: {e.message}")
    except Exception as e:
        result = {
            "detail": "Internal server error",
            "status": "error",
            "code": "INTERNAL_ERROR",
        }
        status = 500
        state.add_log("ERROR", "异常",
                       f"{method} {path}: {e}", traceback.format_exc())
    else:
        elapsed = (time.perf_counter() - t0) * 1000
        state.add_log("INFO", "API请求",
                       f"{method} {path} → {status} ({elapsed:.1f}ms)")

        # 记录调试信息
        state.add_debug({
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "method": method, "path": path,
            "request_params": _sanitize(body),
            "response_body": _sanitize(result) if isinstance(result, dict) else {},
            "status_code": status, "elapsed_ms": round(elapsed, 3),
        })

        # 记录读写操作时间戳
        if path.startswith("/api/data/read") or path.startswith("/api/rw/"):
            from web.backend.handlers.health import record_read, record_write
            if "read" in path.lower():
                record_read()
            elif "write" in path.lower():
                record_write()

    json_response(handler, result, status)


def _sanitize(data):
    """脱敏敏感字段"""
    if isinstance(data, list):
        return [_sanitize(item) for item in data]
    if not isinstance(data, dict):
        return data
    result = {}
    sensitive_keys = {"password", "token", "secret", "auth", "api_key"}
    for k, v in data.items():
        if any(s in k.lower() for s in sensitive_keys):
            result[k] = "******"
        elif isinstance(v, dict):
            result[k] = _sanitize(v)
        elif isinstance(v, list):
            result[k] = [_sanitize(item) for item in v]
        else:
            result[k] = v
    return result


# ═══════════════════════════════════════════════════
#  HTTP Server
# ═══════════════════════════════════════════════════


class ScadaHandler(SimpleHTTPRequestHandler):

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", _CORS_ORIGIN)
        self.send_header("Access-Control-Allow-Methods",
                         "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers",
                         "Content-Type, Authorization")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = dict(urllib.parse.parse_qsl(parsed.query))

        if path.startswith("/api/"):
            handle_api(self, "GET", path, query, {})
            return

        # 前端静态文件
        if path == "/" or path == "/index.html":
            file_response(self, os.path.join(_FRONTEND_DIR, "index.html"),
                          "text/html")
            return

        file_path = _frontend_file_path(path)
        if file_path is None:
            self.send_error(403)
            return
        if os.path.exists(file_path) and os.path.isfile(file_path):
            ext = os.path.splitext(file_path)[1].lower()
            mime = {
                ".html": "text/html", ".css": "text/css",
                ".js": "application/javascript", ".json": "application/json",
                ".png": "image/png", ".svg": "image/svg+xml",
                ".csv": "text/csv", ".txt": "text/plain",
                ".ico": "image/x-icon",
            }.get(ext, "application/octet-stream")
            file_response(self, file_path, mime)
            return

        # Vue history mode fallback: /connection, /data, etc. return the SPA.
        if "." not in os.path.basename(path):
            file_response(self, os.path.join(_FRONTEND_DIR, "index.html"),
                          "text/html")
            return

        self.send_error(404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = dict(urllib.parse.parse_qsl(parsed.query))

        if path.startswith("/api/"):
            content_type = self.headers.get("Content-Type", "")
            body = {}
            if "multipart/form-data" in content_type:
                body = self._parse_multipart(content_type)
            elif "application/json" in content_type:
                body = parse_body(self)
            else:
                body = parse_body(self)
            handle_api(self, "POST", path, query, body)
            return

        self.send_error(404)

    def _parse_multipart(self, content_type):
        """简易 multipart 解析 — 仅处理单个 file 字段"""
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw = self.rfile.read(length)
            boundary = None
            for part in content_type.split(";"):
                if "boundary=" in part:
                    boundary = part.split("boundary=")[1].strip().strip('"')
            if not boundary:
                logger.warning("multipart 解析失败: 缺少 boundary")
                return {}
            boundary_bytes = boundary.encode("utf-8")
            parts = raw.split(boundary_bytes)
            for part in parts:
                if b"filename=" in part:
                    header, _, content = part.partition(b"\r\n\r\n")
                    content = content.rstrip(b"\r\n--")
                    filename = "upload.csv"
                    for line in header.decode("utf-8", errors="replace").split("\r\n"):
                        if "filename=" in line:
                            fn = line.split("filename=")[1].strip().strip('"')
                            if fn:
                                filename = fn
                    # 通过 tag_loader 统一解析 CSV
                    tmp_path = None
                    try:
                        with tempfile.NamedTemporaryFile(
                            suffix=".csv", delete=False
                        ) as tmp:
                            tmp.write(content)
                            tmp_path = tmp.name
                        tag_infos = parse_csv_metadata(tmp_path)
                        tags = [
                            {
                                "id": t.tag_id, "name": t.tag_name,
                                "dataType": t.data_type,
                                "description": t.description,
                                "defaultValue": t.default_value,
                                "unit": t.unit, "group": t.group,
                                "minValue": t.min_value,
                                "maxValue": t.max_value,
                            }
                            for t in tag_infos
                        ]
                    finally:
                        if tmp_path:
                            os.remove(tmp_path)
                    # 只返回解析结果，由 handler 决定是否导入
                    return {
                        "total": len(tags),
                        "success": 0, "failed": 0, "duplicates": 0, "warnings": 0,
                        "tags": tags, "errors": [],
                    }
            logger.warning("multipart 解析: 未找到文件内容")
            return {}
        except Exception as e:
            logger.exception("multipart 解析异常: %s", e)
            return {}

    def log_message(self, format, *args):
        pass  # 抑制标准 HTTP 日志，使用 logging


# ═══════════════════════════════════════════════════
#  启动入口
# ═══════════════════════════════════════════════════


def _create_server():
    """创建 HTTP 服务；默认地址不可绑定时自动尝试 localhost 和后续端口。"""
    hosts = []
    for host in (SERVER_HOST, "127.0.0.1", "localhost"):
        if host not in hosts:
            hosts.append(host)

    attempts = []
    for host in hosts:
        attempts.append((host, SERVER_PORT))
        for offset in range(1, 6):
            attempts.append((host, SERVER_PORT + offset))

    last_error = None
    for host, port in attempts:
        try:
            server = ThreadingHTTPServer((host, port), ScadaHandler)
            return server, host, port
        except OSError as e:
            last_error = e
            logger.warning("绑定 %s:%s 失败: %s", host, port, e)

    raise RuntimeError(f"无法启动 Web 服务，最后一次错误: {last_error}")


def main():
    server, bound_host, bound_port = _create_server()
    info = service_info()
    banner = (
        "\n"
        "╔══════════════════════════════════════════════╗\n"
        "║   KingSCADA Web 监控系统 v1.1               ║\n"
        "╠══════════════════════════════════════════════╣\n"
        f"║   前端: http://localhost:{bound_port}              ║\n"
        f"║   健康: http://localhost:{bound_port}/api/health   ║\n"
        f"║   模式: {info['mode']} (requested={info['requestedMode']}){'':<21s}║\n"
        "╚══════════════════════════════════════════════╝"
    )
    print(banner)
    logger.info("SCADA Web 启动 → http://%s:%s", bound_host, bound_port)
    logger.info("模式=%s, tags=%s, cors=%s, readonly=%s",
                info["mode"], scada.tag_count,
                _CORS_ORIGIN, _READ_ONLY)
    state.add_log("INFO", "系统", f"SCADA Web 启动 → http://localhost:{bound_port}")
    state.add_log("INFO", "系统",
                   f"{info['mode']} 模式, {scada.tag_count} 个变量")
    if info["lastError"]:
        state.add_log("WARNING", "系统", info["lastError"])
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.server_close()


if __name__ == "__main__":
    main()
