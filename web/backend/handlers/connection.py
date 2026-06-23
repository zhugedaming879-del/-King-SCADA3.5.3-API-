"""
handlers/connection.py — 连接管理路由
"""
from ..state import state

ROUTES = []


def _status(handler, query, body, params):
    from ..main import scada, service_info
    info = service_info()
    info.update({
        "server": "Mock SCADA Server" if info["usingMock"] else getattr(scada, "_config", {}).get("server", ""),
        "message": ("Mock 模式" if info["usingMock"] else "Real 模式") +
                   ("，已连接" if info["connected"] else "，未连接"),
    })
    return info


def _test(handler, query, body, params):
    from ..main import scada, service_info
    result = scada.test_connection(body or {})
    result.update(service_info())
    return result


def _connect(handler, query, body, params):
    from ..main import scada, service_info
    result = scada.connect(body or {})
    result.update(service_info())
    state.add_log("INFO", "连接", result.get("message", "连接请求完成"))
    return result


def _disconnect(handler, query, body, params):
    from ..main import scada, service_info
    result = scada.disconnect()
    result.update(service_info())
    state.add_log("INFO", "连接", result.get("message", "断开请求完成"))
    return result


ROUTES = [
    ("/api/connection/status",     ("GET",),         _status),
    ("/api/connection/test",       ("POST",),        _test),
    ("/api/connection/connect",    ("POST",),        _connect),
    ("/api/connection/disconnect", ("POST",),        _disconnect),
]
