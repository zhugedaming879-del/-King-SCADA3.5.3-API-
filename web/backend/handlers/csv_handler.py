"""
handlers/csv_handler.py — CSV 导入 / 标签管理路由
"""
from ..state import state

ROUTES = []


def _tags(handler, query, body, params):
    from ..main import scada
    return [{"id": t["id"], "name": t["name"], "dataType": t["dataType"],
             "description": t.get("description", ""), "defaultValue": t.get("defaultValue", ""),
             "unit": t.get("unit", ""), "group": t.get("group", ""),
             "minValue": t.get("minValue", ""), "maxValue": t.get("maxValue", "")}
            for t in scada.get_all_tags()]


def _template(handler, query, body, params):
    template = (
        "id,name,dataType,description,defaultValue,unit,group,minValue,maxValue\n"
        "17952,A1_测试_浮点数,DOUBLE,测试浮点变量,20.0,,Group1,0,999999\n"
        "17953,A1_测试_整形,INT32,测试整型变量,0,,Group1,0,999999\n"
        "17954,A1_测试_二进制,DISC,开关量变量,false,,Group2,,\n"
    )
    from ..main import csv_response
    csv_response(handler, template, "scada_template.csv")
    return None


def _upload(handler, query, body, params):
    """CSV 上传并导入"""
    from ..main import scada
    if isinstance(body, dict) and "tags" in body:
        tags = body["tags"]
        if tags:
            tags = [{**t, "group": t.get("group") or ""} for t in tags]
            result = scada.import_tags(tags)
            body["success"] = result["added"] + result["updated"]
            body["duplicates"] = 0
    return body


def _preview(handler, query, body, params):
    """CSV 预览（仅解析，不导入）"""
    return body if isinstance(body, dict) else {"total": 0, "tags": [], "errors": ["未检测到上传文件"]}


ROUTES = [
    ("/api/csv/tags",     ("GET",),  _tags),
    ("/api/csv/template", ("GET",),  _template),
    ("/api/csv/upload",   ("POST",), _upload),
    ("/api/csv/preview",  ("POST",), _preview),
]
