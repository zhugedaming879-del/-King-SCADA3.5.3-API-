"""
handlers/rw.py — 读写操作路由
"""
import time

from ..state import state
from ..exceptions import HTTPError

ROUTES = []


def _batch_read(handler, query, body, params):
    from ..main import scada
    tag_ids = body.get("tag_ids", []) or []
    if not tag_ids:
        raise HTTPError("请指定 tag_ids", 400)
    t0 = time.perf_counter()
    results = scada.read_tags(tag_ids)
    elapsed = (time.perf_counter() - t0) * 1000
    ok = sum(1 for r in results if r.get("status") == "success")
    state.add_history({"type": "批量读取", "target": f"IDs: {len(tag_ids)}",
                        "writeValue": "-", "successCount": ok,
                        "failCount": len(tag_ids) - ok,
                        "elapsed_ms": round(elapsed, 3),
                        "message": f"成功 {ok}/{len(tag_ids)}"})
    return {"total": len(results), "success": ok, "failed": len(results) - ok,
            "elapsed_ms": round(elapsed, 3), "results": results}


def _bulk_write(handler, query, body, params):
    from ..main import scada
    tag_ids = body.get("tag_ids", [])
    value = body.get("value", "")
    if not tag_ids:
        raise HTTPError("请指定 tag_ids", 400)

    if not body.get("confirm", False):
        preview, warnings = [], []
        for tid in tag_ids:
            tag = scada.get_tag(tid)
            if not tag:
                warnings.append(f"Tag 不存在: {tid}")
                continue
            preview.append({"tag_id": tid, "tag_name": tag["name"],
                           "dataType": tag["dataType"], "requestedValue": value,
                           "minValue": tag.get("minValue", ""),
                           "maxValue": tag.get("maxValue", "")})
        return {"preview": preview, "warnings": warnings, "total": len(preview),
                "requireConfirm": True, "message": "请确认后再次发送 (confirm=true)"}

    pairs = {int(tid): value for tid in tag_ids}
    results = scada.write_tags(pairs)
    ok = sum(1 for r in results if r.get("status") == "success")
    state.add_history({"type": "批量写入", "target": f"IDs: {tag_ids[:5]}...",
                        "writeValue": str(value), "successCount": ok,
                        "failCount": len(tag_ids) - ok, "elapsed_ms": 0,
                        "message": f"成功 {ok}/{len(tag_ids)}"})
    return {"total": len(results), "success": ok, "failed": len(results) - ok,
            "results": results}


def _batch_write(handler, query, body, params):
    """批量写入，每个 tag 可有不同值"""
    from ..main import scada
    writes = body.get("writes", body.get("items", [])) or []
    if not writes:
        raise HTTPError("请指定 writes", 400)

    pairs = {}
    for item in writes:
        if not isinstance(item, dict):
            raise HTTPError("writes 每项必须是对象", 400)
        tid = item.get("tag_id", item.get("id"))
        if tid is None:
            raise HTTPError("writes 每项必须包含 tag_id", 400)
        pairs[int(tid)] = item.get("value", "")

    if not body.get("confirm", False):
        preview, warnings = [], []
        for tid, value in pairs.items():
            tag = scada.get_tag(tid)
            if not tag:
                warnings.append(f"Tag 不存在: {tid}")
                continue
            preview.append({"tag_id": tid, "tag_name": tag["name"],
                            "dataType": tag["dataType"], "requestedValue": value,
                            "minValue": tag.get("minValue", ""),
                            "maxValue": tag.get("maxValue", "")})
        return {"preview": preview, "warnings": warnings, "total": len(preview),
                "requireConfirm": True, "message": "请确认后再次发送 (confirm=true)"}

    results = scada.write_tags(pairs)
    ok = sum(1 for r in results if r.get("status") == "success")
    state.add_history({"type": "批量写入", "target": f"IDs: {list(pairs)[:5]}...",
                        "writeValue": "mixed", "successCount": ok,
                        "failCount": len(results) - ok, "elapsed_ms": 0,
                        "message": f"成功 {ok}/{len(results)}"})
    return {"total": len(results), "success": ok, "failed": len(results) - ok,
            "results": results}


def _single_read(handler, query, body, params):
    from ..main import scada
    results = scada.read_tags([int(params["tag_id"])])
    if not results:
        raise HTTPError("Tag not found", 404)
    return results[0]


def _single_write(handler, query, body, params):
    from ..main import scada
    tid = body.get("tag_id")
    if body.get("tag_name"):
        tag = scada.get_tag_by_name(body["tag_name"])
        if not tag:
            raise HTTPError(f"Tag not found: {body['tag_name']}", 404)
        tid = tag["id"]
    if not tid:
        raise HTTPError("请提供 tag_id 或 tag_name", 400)

    if not body.get("confirm", False):
        tag = scada.get_tag(tid)
        if not tag:
            raise HTTPError(f"Tag not found: {tid}", 404)
        return {"preview": {"tag_id": tid, "tag_name": tag["name"],
                           "dataType": tag["dataType"],
                           "requestedValue": body.get("value", ""),
                           "minValue": tag.get("minValue", ""),
                           "maxValue": tag.get("maxValue", "")},
                "requireConfirm": True,
                "message": f"确认向 [{tag['name']}] 写入 {body.get('value', '')}？"}

    result = scada.write_tag(tid, body.get("value", ""))
    if result.get("status") != "success":
        raise HTTPError(result.get("error", "写入失败"), 400)
    state.add_history({"type": "单个写入", "target": f"ID={tid}",
                        "writeValue": str(body.get("value", "")),
                        "successCount": 1, "failCount": 0,
                        "elapsed_ms": result.get("elapsed_ms", 0),
                        "message": "写入成功"})
    return result


def _preview(handler, query, body, params):
    from ..main import scada
    tag_ids = body.get("tag_ids", [])
    value = body.get("value", "")
    preview = []
    for tid in tag_ids:
        tag = scada.get_tag(tid)
        if tag:
            preview.append({"tag_id": tid, "tag_name": tag["name"],
                           "dataType": tag["dataType"], "requestedValue": value,
                           "minValue": tag.get("minValue", ""),
                           "maxValue": tag.get("maxValue", ""),
                           "group": tag.get("group", "")})
    return {"preview": preview, "total": len(preview)}


ROUTES = [
    ("/api/rw/batch-read",          ("POST",), _batch_read),
    ("/api/rw/batch-write",         ("POST",), _batch_write),
    ("/api/rw/bulk-write",          ("POST",), _bulk_write),
    ("/api/rw/single-write",        ("POST",), _single_write),
    ("/api/rw/preview",             ("POST",), _preview),
]
