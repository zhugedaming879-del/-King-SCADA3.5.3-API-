"""
tag_loader.py — 从 CSV 加载 tag 列表，一次解析全部 TagID

CSV 格式（UTF-8，带表头）:

    tag_name,alias,initial_value
    Tag_温度,temp,0.0
    Tag_压力,pressure,0.0
    Tag_阀门状态,valve,0

列说明:
    tag_name      (必填) — KingSCADA 变量名
    alias         (选填) — Python 代码中使用的短别名，缺省等于 tag_name
    initial_value (选填) — 写入 demo 用的初始值，缺省为 0

用法:
    from tag_loader import load_tags

    client.connect()
    tags = load_tags(client, "tags.csv")

    # tags 结构: {alias: TagInfo}
    print(tags["float_val"].tag_id)    # → 12345
    print(tags["float_val"].tag_name)  # → "A1_测试_浮点数"

    # 批量读
    results = client.read_tags_by_id([t.tag_id for t in tags.values()])

    # 批量写
    client.write_tags_by_id({t.tag_id: t.initial_value for t in tags.values()})
"""

import csv
import os
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class TagInfo:
    """单个 tag 的完整信息"""
    tag_name: str
    tag_id: int
    alias: str
    initial_value: Optional[str] = None


def _read_csv(csv_path: str) -> List[dict]:
    """读取 CSV，返回各行 dict 列表"""

    if not os.path.exists(csv_path):
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    with open(csv_path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        raise ValueError(f"CSV is empty: {csv_path}")

    if "tag_name" not in rows[0]:
        raise KeyError("CSV must have a 'tag_name' column")

    return rows


def _resolve_tags(client, rows: List[dict]) -> Dict[str, TagInfo]:
    """
    一次批量查询所有 tag_name → tag_id，组装 TagInfo 字典
    """

    tag_names = [row["tag_name"].strip() for row in rows]
    name_id_map = client.get_tag_ids(tag_names)

    tags: Dict[str, TagInfo] = {}

    for row in rows:
        name = row["tag_name"].strip()
        alias = row.get("alias", "").strip() or name
        initial = row.get("initial_value", None)

        if alias in tags:
            raise ValueError(f"Duplicate alias: {alias}")

        tags[alias] = TagInfo(
            tag_name=name,
            tag_id=name_id_map[name],
            alias=alias,
            initial_value=initial,
        )

    return tags


def load_tags(client, csv_path: str) -> Dict[str, TagInfo]:
    """
    从 CSV 加载 tag 并一次性解析全部 TagID

    Args:
        client: 已连接的 KingScadaClient
        csv_path: CSV 文件路径

    Returns:
        dict[str, TagInfo] — key 为 alias
    """

    rows = _read_csv(csv_path)
    return _resolve_tags(client, rows)
