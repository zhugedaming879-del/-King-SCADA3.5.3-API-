"""
handlers/data.py — 数据监控路由
"""
from ..state import state
from ..exceptions import HTTPError
from ..validation import require_fields, require_list_of_int

ROUTES = []


def _groups(handler, query, body, params):
    from ..main import scada
    tags = scada.get_all_tags()
    return sorted(set(t["group"] for t in tags if t.get("group")))


def _types(handler, query, body, params):
    from ..main import scada
    tags = scada.get_all_tags()
    return sorted(set(t["dataType"] for t in tags if t.get("dataType")))


def _read_single(handler, query, body, params):
    from ..main import scada
    results = scada.read_tags([int(params["tag_id"])])
    return results[0] if results else None


def _read_batch(handler, query, body, params):
    from ..main import scada
    tag_ids = body.get("tag_ids", []) or []
    if body.get("id_from") and body.get("id_to"):
        tag_ids = list(set(tag_ids + list(range(body["id_from"], body["id_to"] + 1))))
    all_tags = scada.get_all_tags()
    if body.get("group"):
        tag_ids = list(set(tag_ids + [t["id"] for t in all_tags if t["group"] == body["group"]]))
    if not tag_ids:
        tag_ids = [t["id"] for t in all_tags][:20]
    results = scada.read_tags(tag_ids)
    return {"results": results, "total": len(results),
            "elapsed_ms": sum(r.get("elapsed_ms", 0) for r in results)}


def _tags_list(handler, query, body, params):
    from ..main import scada
    all_tags = scada.get_all_tags()
    kw = query.get("keyword", "").lower()
    dt = query.get("dataType", "")
    grp = query.get("group", "")
    page = int(query.get("page", 1))
    ps = int(query.get("pageSize", 50))

    if kw:
        all_tags = [t for t in all_tags if kw in t["name"].lower() or kw in str(t["id"])]
    if dt:
        all_tags = [t for t in all_tags if t["dataType"].upper() == dt.upper()]
    if grp:
        all_tags = [t for t in all_tags if t.get("group") == grp]

    total = len(all_tags)
    start = (page - 1) * ps
    items = all_tags[start:start + ps]
    return {"items": items, "total": total, "page": page, "pageSize": ps}


def _tag_payload(body: dict) -> dict:
    return body.get("tag") if isinstance(body.get("tag"), dict) else body


def _save_tag(handler, query, body, params):
    """保存/更新单个 tag 元数据"""
    from ..main import scada
    require_fields(body, "tag_id")
    tag_id = int(body["tag_id"])
    updates = {k: body[k] for k in ("unit", "group", "description", "minValue", "maxValue")
               if k in body}
    if not updates:
        raise HTTPError("没有需要更新的字段", 400, code="NO_UPDATES")
    result = scada.save_tag(tag_id, updates)
    if result is None:
        raise HTTPError(f"Tag not found: {tag_id}", 404, code="TAG_NOT_FOUND")
    return {"tag": result, "status": "success"}


def _upsert_tag(handler, query, body, params):
    """新增或完整更新单个 tag 元数据。"""
    from ..main import scada
    tag = _tag_payload(body)
    require_fields(tag, "id", "name")
    original_tag_id = body.get("original_tag_id", body.get("tag_id"))
    result = scada.upsert_tag(tag, original_tag_id)
    if result is None:
        raise HTTPError("Tag save failed", 400, code="TAG_SAVE_FAILED")
    return {"tag": result, "status": "success"}


def _import_tags(handler, query, body, params):
    """导入前端已筛选/确认过的 tag 列表。"""
    from ..main import scada
    tags = body.get("tags", [])
    if not isinstance(tags, list) or not tags:
        raise HTTPError("请提供 tags", 400, code="MISSING_FIELD")
    tags = [{**t, "group": t.get("group") or ""} for t in tags]
    result = scada.import_tags(tags)
    result["status"] = "success"
    return result


def _delete_tags(handler, query, body, params):
    """批量删除 tag"""
    from ..main import scada
    if not body.get("confirm", False):
        raise HTTPError("Delete tags requires confirm=true", 400, code="CONFIRM_REQUIRED")
    tag_ids = require_list_of_int(body.get("tag_ids", []), "tag_ids")
    if not tag_ids:
        raise HTTPError("请指定 tag_ids", 400, code="MISSING_FIELD")
    count = scada.delete_tags(tag_ids)
    return {"deleted": count, "total": len(tag_ids), "status": "success"}


def _batch_update_tags(handler, query, body, params):
    """批量更新 tag 元数据"""
    from ..main import scada
    if not body.get("confirm", False):
        raise HTTPError("Batch update requires confirm=true", 400, code="CONFIRM_REQUIRED")
    tag_ids = require_list_of_int(body.get("tag_ids", []), "tag_ids")
    if not tag_ids:
        raise HTTPError("请指定 tag_ids", 400, code="MISSING_FIELD")
    updates = {k: body[k] for k in ("unit", "group", "description", "minValue", "maxValue")
               if k in body}
    if not updates:
        raise HTTPError("没有需要更新的字段", 400, code="NO_UPDATES")
    count = scada.batch_update_tags(tag_ids, updates)
    return {"updated": count, "total": len(tag_ids), "status": "success"}


ROUTES = [
    ("/api/data/groups",                    ("GET",),  _groups),
    ("/api/data/types",                     ("GET",),  _types),
    ("/api/data/read/{tag_id}",             ("GET",),  _read_single),
    ("/api/data/read",                      ("POST",), _read_batch),
    ("/api/data/tags",                      ("GET",),  _tags_list),
    ("/api/data/tags/save",                 ("POST",), _save_tag),
    ("/api/data/tags/upsert",               ("POST",), _upsert_tag),
    ("/api/data/tags/import",               ("POST",), _import_tags),
    ("/api/data/tags/delete",               ("POST",), _delete_tags),
    ("/api/data/tags/batch-update",         ("POST",), _batch_update_tags),
]
