"""
handlers/health.py — 健康检查路由
"""
import time
from ..state import state

ROUTES = []

# 启动时间戳
_START_TIME = time.time()
_LAST_READ_TIME = 0.0
_LAST_WRITE_TIME = 0.0


def record_read():
    """记录一次成功读取的时间戳（由调用方触发）"""
    global _LAST_READ_TIME
    _LAST_READ_TIME = time.time()


def record_write():
    """记录一次成功写入的时间戳"""
    global _LAST_WRITE_TIME
    _LAST_WRITE_TIME = time.time()


def _health(handler, query, body, params):
    from ..main import scada, service_info
    uptime = time.time() - _START_TIME
    info = service_info()
    return {
        "status": "ok",
        "version": "1.1.0",
        **info,
        "tags": scada.tag_count,
        "uptime_seconds": round(uptime, 1),
        "last_read_seconds_ago": round(time.time() - _LAST_READ_TIME, 1) if _LAST_READ_TIME else None,
        "last_write_seconds_ago": round(time.time() - _LAST_WRITE_TIME, 1) if _LAST_WRITE_TIME else None,
        "history_entries": state.history_count,
        "log_entries": state.log_count,
    }


def _summary(handler, query, body, params):
    """仪表盘摘要：连接状态 + 质量统计 + 最近错误"""
    from ..main import scada, service_info
    info = service_info()

    tags = scada.get_all_tags()
    tag_ids = [t["id"] for t in tags]
    good_count = 0
    bad_count = 0
    bad_tags = []
    group_stats = {}

    if tag_ids and scada.connected:
        try:
            results = scada.read_tags(tag_ids[:100])  # 限制最多100个
            for r in results:
                gid = r["tag_id"]
                tag = scada.get_tag(gid) or {}
                group = tag.get("group", "未分组")
                if group not in group_stats:
                    group_stats[group] = {"total": 0, "good": 0, "bad": 0}
                group_stats[group]["total"] += 1

                if r.get("quality") == 192:
                    good_count += 1
                    group_stats[group]["good"] += 1
                else:
                    bad_count += 1
                    group_stats[group]["bad"] += 1
                    if len(bad_tags) < 10:
                        bad_tags.append({
                            "tag_id": gid,
                            "tag_name": r.get("tag_name", ""),
                            "value": r.get("value"),
                            "quality": r.get("quality"),
                            "qualityText": r.get("qualityText", ""),
                        })
        except Exception:
            pass

    return {
        "connected": scada.connected,
        "mode": info["mode"],
        "usingMock": info["usingMock"],
        "lastError": info["lastError"],
        "totalTags": len(tags),
        "goodQuality": good_count,
        "badQuality": bad_count,
        "lastReadSecondsAgo": round(time.time() - _LAST_READ_TIME, 1) if _LAST_READ_TIME else None,
        "lastWriteSecondsAgo": round(time.time() - _LAST_WRITE_TIME, 1) if _LAST_WRITE_TIME else None,
        "recentErrors": state.history_count,
        "groups": {k: v for k, v in sorted(group_stats.items(), key=lambda x: -x[1]["total"])[:8]},
        "badTags": bad_tags[:5],
    }


ROUTES = [
    ("/api/health",         ("GET",), _health),
    ("/api/health/summary", ("GET",), _summary),
]
