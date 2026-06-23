"""
handlers/debug.py — API 调试路由
"""
from ..state import state
from ..exceptions import HTTPError

ROUTES = []


def _recent(handler, query, body, params):
    limit = int(query.get("limit", 20))
    items, total = state.get_debug(limit=limit)
    return {"items": items, "total": total}


def _clear(handler, query, body, params):
    if not body.get("confirm", False):
        raise HTTPError("Clear debug requires confirm=true", 400, code="CONFIRM_REQUIRED")
    state.clear_debug()
    return {"message": "已清空"}


def _detail(handler, query, body, params):
    item_id = int(params["id"])
    items, _ = state.get_debug(limit=1000)
    for item in items:
        if int(item.get("id", 0)) == item_id:
            return {"item": item}
    return {"item": None}


ROUTES = [
    ("/api/debug/recent", ("GET",),  _recent),
    ("/api/debug/{id}",   ("GET",),  _detail),
    ("/api/debug/clear",  ("POST",), _clear),
]
