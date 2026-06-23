"""
handlers/sse.py — Server-Sent Events 实时推送

GET /api/sse/subscribe?tag_ids=1,2,3
- 纯标准库实现，无外部依赖
- 每 1 秒推送一批 tag 值变化
- 支持 Last-Event-Id 断线重连
"""
import json
import time
import threading

from ..state import state

ROUTES = []

# 活跃的 SSE 客户端列表
_clients: list = []
_clients_lock = threading.Lock()
_SSE_INTERVAL = 1.0  # 推送间隔（秒）


def _subscribe(handler, query, body, params):
    """
    SSE 订阅端点 — 不返回（保持长连接）

    参数：
        tag_ids (可选): 逗号分隔的 tag ID，不传则推送全部
    """
    tag_ids_str = query.get("tag_ids", "")
    tag_ids = [int(x.strip()) for x in tag_ids_str.split(",") if x.strip()] if tag_ids_str else None

    # 设置 SSE 响应头
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
    handler.send_header("Cache-Control", "no-cache")
    handler.send_header("Connection", "keep-alive")
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("X-Accel-Buffering", "no")  # 禁用 nginx 缓冲
    handler.end_headers()

    client_info = {
        "handler": handler,
        "tag_ids": tag_ids,  # None = 全部
        "last_event_id": query.get("last_event_id", "0"),
        "created": time.time(),
    }

    with _clients_lock:
        _clients.append(client_info)

    event_id = int(client_info["last_event_id"])
    try:
        while True:
            time.sleep(_SSE_INTERVAL)
            event_id += 1

            # 检查连接是否还活跃
            try:
                from ..main import scada
                if not scada.connected:
                    _send_event(handler, event_id, "heartbeat",
                                json.dumps({"connected": False}, ensure_ascii=False))
                    continue

                # 读取 tag 值
                tids = client_info["tag_ids"]
                if tids is None:
                    all_tags = scada.get_all_tags()
                    tids = [t["id"] for t in all_tags][:50]  # 限制 50 个

                if tids:
                    results = scada.read_tags(tids)
                    data = [{
                        "tag_id": r["tag_id"],
                        "tag_name": r["tag_name"],
                        "value": r["value"],
                        "valueStr": r.get("valueStr", str(r["value"]) if r["value"] is not None else ""),
                        "quality": r["quality"],
                        "qualityText": r["qualityText"],
                        "timestamp": r["timestamp"],
                    } for r in results]

                    _send_event(handler, event_id, "update",
                                json.dumps(data, ensure_ascii=False, default=str))
            except Exception as e:
                _send_event(handler, event_id, "error",
                            json.dumps({"error": str(e)}, ensure_ascii=False))

    except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
        pass  # 客户端断开
    finally:
        with _clients_lock:
            if client_info in _clients:
                _clients.remove(client_info)


def _send_event(handler, event_id: int, event_type: str, data: str):
    """发送一个 SSE 事件"""
    try:
        msg = f"id: {event_id}\nevent: {event_type}\ndata: {data}\n\n"
        handler.wfile.write(msg.encode("utf-8"))
        handler.wfile.flush()
    except Exception:
        raise


def broadcast(tag_ids: list = None, event_type: str = "update"):
    """向所有订阅客户端广播事件（供外部模块调用）"""
    # 此函数保留供未来扩展
    pass


ROUTES = [
    ("/api/sse/subscribe", ("GET",), _subscribe),
]
