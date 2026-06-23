"""
handlers/__init__.py — 路由注册与分发

将所有 handler 模块的路由表合并，提供统一的 dispatch() 入口。
"""
from ..exceptions import HTTPError  # re-export
from .connection import ROUTES as _CONN_ROUTES
from .csv_handler import ROUTES as _CSV_ROUTES
from .data import ROUTES as _DATA_ROUTES
from .rw import ROUTES as _RW_ROUTES
from .history import ROUTES as _HISTORY_ROUTES
from .log import ROUTES as _LOG_ROUTES
from .debug import ROUTES as _DEBUG_ROUTES
from .health import ROUTES as _HEALTH_ROUTES
from .sse import ROUTES as _SSE_ROUTES

# 合并全部路由表（顺序决定匹配优先级）
ROUTE_TABLE = (
    _CONN_ROUTES + _CSV_ROUTES + _DATA_ROUTES + _RW_ROUTES +
    _HISTORY_ROUTES + _LOG_ROUTES + _DEBUG_ROUTES + _HEALTH_ROUTES +
    _SSE_ROUTES
)


def match(path: str, pattern: str):
    """简单路径匹配，支持 {param} 占位符"""
    path_parts = path.strip("/").split("/")
    pat_parts = pattern.strip("/").split("/")
    if len(path_parts) != len(pat_parts):
        return None
    params = {}
    for pp, pt in zip(path_parts, pat_parts):
        if pt.startswith("{") and pt.endswith("}"):
            params[pt[1:-1]] = pp
        elif pp.lower() != pt.lower():
            return None
    return params if params else True


def dispatch(method: str, path: str, query: dict, body: dict, handler) -> dict | None:
    """
    在路由表中查找并执行匹配的路由。

    Returns:
        路由处理结果 dict，或 None（表示路由已自行写入响应）。
    """
    p = path.lower()

    for pattern, methods, func in ROUTE_TABLE:
        m = match(p, pattern)
        if m and method in methods:
            return func(handler, query, body, m if isinstance(m, dict) else {})

    raise HTTPError(f"API route not found: {method} {path}", 404, code="ROUTE_NOT_FOUND")
