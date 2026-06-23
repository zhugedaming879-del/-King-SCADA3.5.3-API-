"""
handlers/log.py — 运行日志路由
"""
from ..state import state
from ..exceptions import HTTPError

ROUTES = []


def _get(handler, query, body, params):
    page = int(query.get("page", 1))
    ps = int(query.get("pageSize", 50))
    lv = query.get("level", "")
    kw = query.get("keyword", "")
    src = query.get("source", "")
    offset = (page - 1) * ps
    items, total = state.get_logs(limit=ps, offset=offset,
                                   level=lv, keyword=kw, source=src)
    return {"items": items, "total": total, "page": page, "pageSize": ps}


def _clear(handler, query, body, params):
    if not body.get("confirm", False):
        raise HTTPError("Clear logs requires confirm=true", 400, code="CONFIRM_REQUIRED")
    state.clear_logs()
    return {"message": "已清空"}


def _levels(handler, query, body, params):
    return {"levels": ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]}


def _export(handler, query, body, params):
    from ..main import csv_response
    items, _ = state.get_logs(limit=100000)
    csv_text = "时间,级别,来源,消息,详情\n"
    for e in items:
        d = str(e.get("detail", "")).replace(",", ";").replace("\n", "|")
        csv_text += (f'{e.get("time", "")},{e.get("level", "")},'
                     f'{e.get("source", "")},{e.get("message", "")},{d}\n')
    csv_response(handler, csv_text, "scada_logs.csv")
    return None


ROUTES = [
    ("/api/logs",        ("GET",), _get),
    ("/api/logs/levels", ("GET",), _levels),
    ("/api/logs/clear",  ("POST",), _clear),
    ("/api/logs/export", ("GET",), _export),
]
