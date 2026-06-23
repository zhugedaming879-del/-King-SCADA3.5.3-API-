"""
handlers/history.py — 读写历史路由
"""
from ..state import state
from ..exceptions import HTTPError

ROUTES = []


def _recent(handler, query, body, params):
    limit = int(query.get("limit", 5))
    items, total = state.get_history(limit=limit)
    return {"items": items, "total": total}


def _all(handler, query, body, params):
    page = int(query.get("page", 1))
    ps = int(query.get("pageSize", 100))
    offset = (page - 1) * ps
    items, total = state.get_history(limit=ps, offset=offset)
    date_from = query.get("from", "")
    date_to = query.get("to", "")
    if date_from:
        items = [e for e in items if e.get("time", "") >= date_from]
    if date_to:
        items = [e for e in items if e.get("time", "") <= date_to]
    return {"items": items, "total": total, "page": page, "pageSize": ps}


def _export(handler, query, body, params):
    from ..main import csv_response
    items, _ = state.get_history(limit=10000)
    csv_text = "时间,类型,目标,写入值,成功,失败,耗时,返回信息\n"
    for e in items:
        csv_text += (f'{e.get("time", "")},{e.get("type", "")},'
                     f'{e.get("target", "")},{e.get("writeValue", "")},'
                     f'{e.get("successCount", 0)},{e.get("failCount", 0)},'
                     f'{e.get("elapsed_ms", 0)},{e.get("message", "")}\n')
    csv_response(handler, csv_text, "scada_history.csv")
    return None


def _clear(handler, query, body, params):
    if not body.get("confirm", False):
        raise HTTPError("Clear history requires confirm=true", 400, code="CONFIRM_REQUIRED")
    state.clear_history()
    return {"message": "已清空"}


ROUTES = [
    ("/api/history/recent", ("GET",),  _recent),
    ("/api/history/all",    ("GET",),  _all),
    ("/api/history/export", ("GET",),  _export),
    ("/api/history/clear",  ("POST",), _clear),
]
