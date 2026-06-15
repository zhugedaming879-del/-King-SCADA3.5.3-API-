"""
tag_loader.py — 从 CSV 加载 tag 列表，一次批量解析全部 TagID

支持两种 CSV 格式：

格式 A: 简易 CSV（手工维护）
    tag_name,alias,initial_value
    A1_测试_浮点数,float_val,0.0
    A1_测试_整形,int_val,0

格式 B: KingSCADA 工程导出 CSV（自动识别）
    CSV_TAG_FILE_START
    ...
    IO_DISC_START
    ContainerType,TagID,TagName,...
    1,10126,P58FLXLQ_A_GFM,...
    IO_DISC_END
    IO_FLOAT_START
    ...
    IO_FLOAT_END
    CSV_TAG_FILE_END

用法:
    from tag_loader import load_tags

    client.connect()
    tags = load_tags(client, "tags.csv")   # {alias: TagInfo}

    # 批量读
    tids = [t.tag_id for t in tags.values()]
    results = client.read_tags_by_id(tids)

    # 批量写
    client.write_tags_by_id({t.tag_id: 99.0 for t in tags.values()})
"""

import csv
import io
import os
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class TagInfo:
    """单个 tag 的完整信息"""
    tag_name: str
    tag_id: int
    alias: str
    tag_type: str = ""          # 所属分区名称，如 IO_DISC / IO_FLOAT
    description: str = ""       # Description 字段
    initial_value: str = ""


# ── 编码检测 ────────────────────────────────────

_ENCODINGS = ["utf-8-sig", "gbk", "gb2312", "utf-8"]


def _read_text(path: str) -> str:
    """尝试多种编码读取文件，返回解码后的全文"""

    raw = None
    with open(path, "rb") as f:
        raw = f.read()

    for enc in _ENCODINGS:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue

    # 最后的兜底：用 GBK + errors='replace'
    return raw.decode("gbk", errors="replace")


# ── 格式检测 ────────────────────────────────────

def _is_kingscada_export(text: str) -> bool:
    """快速判断是否为 KingSCADA 工程导出格式"""
    return "_START" in text[:4096] and "TagID" in text[:4096]


# ── 格式 A：简易 CSV ────────────────────────────

def _parse_simple(text: str) -> List[dict]:
    """解析简易 CSV，返回 row dict 列表"""

    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)

    if not rows:
        raise ValueError("CSV is empty")

    if "tag_name" not in rows[0]:
        raise KeyError("Simple CSV must have a 'tag_name' column")

    return rows


# ── 格式 B：KingSCADA 工程导出 ────────────────────

# 分区 → (是否有数据, 导出列索引)
# 列索引规则：第 1 列 ContainerType，第 2 列 TagID，第 3 列 TagName，第 4 列 Description
SECTION_INFO = {
    "IO_DISC":    (True,),
    "IO_INT32":   (True,),
    "IO_FLOAT":   (True,),
    "IO_INT64":   (True,),
    "IO_DOUBLE":  (True,),
    "IO_STRING":  (True,),
    "MEM_DISC":   (True,),
    "MEM_INT32":  (True,),
    "MEM_FLOAT":  (True,),
    "MEM_INT64":  (True,),
    "MEM_DOUBLE": (True,),
    "MEM_STRING": (True,),
    "REF_TAG":    (True,),
    "STRUCT_TAG": (True,),
}

SECTION_NAMES = tuple(SECTION_INFO.keys())


def _parse_kingscada(text: str) -> List[dict]:
    """
    解析 KingSCADA 工程导出 CSV

    CSV 结构:
        CSV_TAG_FILE_START
        <SECTION>_START
        ContainerType,TagID,TagName,...         ← 表头行
        1,12345,TagName,...                     ← 数据行
        <SECTION>_END
        ,,,,,,...                               ← 空填充行
        CSV_TAG_FILE_END

    返回: [{"tag_name": ..., "tag_id": ..., "tag_type": ...}, ...]
    """

    lines = text.splitlines()
    rows: List[dict] = []
    tag_name_set: set = set()

    i = 0
    while i < len(lines):
        line = lines[i].strip()

        # 检测分区开始标记: <NAME>_START
        section = _match_section_start(line)
        if section:
            i += 1
            # 跳过表头行（包含 TagID,TagName）
            if i < len(lines) and "TagID" in lines[i] and "TagName" in lines[i]:
                i += 1

            # 解析数据行直到 _END 或下一个 _START
            while i < len(lines):
                curr = lines[i].strip()

                # 结束条件
                if curr.startswith(section + "_END"):
                    i += 1
                    break
                if _match_section_start(curr):
                    break

                # 跳过空行和全逗号填充行
                if not curr or all(c in (",", "\t") for c in curr):
                    i += 1
                    continue

                # 尝试提取 Col2(TagID) 和 Col3(TagName) 和 Col4(Description)
                tag_data = _extract_tag_row(curr, section)
                if tag_data:
                    name = tag_data["tag_name"]
                    # 防止重复（同一 tag_name 可能出现在多个分区，保留第一个）
                    if name not in tag_name_set:
                        tag_name_set.add(name)
                        rows.append(tag_data)

                i += 1
        else:
            i += 1

    return rows


def _match_section_start(line: str) -> Optional[str]:
    """如果行是 <NAME>_START，返回 NAME；否则返回 None"""

    if line.endswith("_START") and line != "CSV_TAG_FILE_START":
        name = line[:-6]  # 去掉 _START
        if name in SECTION_NAMES:
            return name
    return None


def _extract_tag_row(line: str, section: str) -> Optional[dict]:
    """
    从一行 KingSCADA CSV 数据中提取 TagID, TagName, Description

    KingSCADA 导出格式（每列用逗号分隔）:
        索引 0: ContainerType
        索引 1: TagID
        索引 2: TagName
        索引 3: Description

    返回: {"tag_name": ..., "tag_id": ..., "tag_type": ..., "description": ...}
    """

    parts = line.split(",")

    if len(parts) < 3:
        return None

    # ContainerType (idx 0) 必须是数字或为空（部分模板引用可能为空）
    container = parts[0].strip()
    if container and not container.isdigit():
        return None

    # TagID (idx 1)
    tag_id_str = parts[1].strip()
    if not tag_id_str or not tag_id_str.isdigit():
        return None

    # TagName (idx 2)
    tag_name = parts[2].strip()
    if not tag_name:
        return None

    # Description (idx 3, 可选)
    description = ""
    if len(parts) >= 4:
        description = parts[3].strip()

    return {
        "tag_name": tag_name,
        "tag_id": int(tag_id_str),
        "tag_type": section,
        "description": description,
    }


# ── 统一入口 ────────────────────────────────────

def load_tags(client, csv_path: str) -> Dict[str, TagInfo]:
    """
    从 CSV 加载 tag 并一次性批量解析全部 TagID

    自动识别格式:
      - KingSCADA 导出格式（含 _START/_END 分区标记）→ 解析 Col2/Col3
      - 简易格式（tag_name,alias,initial_value）→ 直接读取

    Args:
        client: 已连接的 KingScadaClient (需已 connect)
        csv_path: CSV 文件路径

    Returns:
        dict[str, TagInfo] — key 为 alias（KingSCADA 格式中 alias = tag_name）
    """

    text = _read_text(csv_path)

    if _is_kingscada_export(text):
        row_dicts = _parse_kingscada(text)
    else:
        row_dicts = _parse_simple(text)

    if not row_dicts:
        raise ValueError(f"No valid tag rows found in: {csv_path}")

    # 提取 tag_name 列表
    tag_names = [r["tag_name"] for r in row_dicts]

    # 一次性批量解析全部 TagID
    name_id_map = client.get_tag_ids(tag_names)

    # 按 tag_id 升序排列（KingSCADA 导出按分区写入，id 无序）
    sorted_rows = sorted(row_dicts, key=lambda r: name_id_map[r["tag_name"]])

    # 组装 TagInfo 字典
    tags: Dict[str, TagInfo] = {}

    for row in sorted_rows:
        name = row["tag_name"]

        # alias：简易 CSV 用 alias 列；KingSCADA 导出用 tag_name
        alias = row.get("alias", "").strip() or name

        if alias in tags:
            raise ValueError(f"Duplicate alias: {alias}")

        tags[alias] = TagInfo(
            tag_name=name,
            tag_id=name_id_map[name],
            alias=alias,
            tag_type=row.get("tag_type", ""),
            description=row.get("description", ""),
            initial_value=row.get("initial_value", ""),
        )

    return tags
