"""
tag_loader.py — CSV tag 解析与加载

支持三种 CSV 格式：

格式 A: 用户友好 CSV（utf-8，GUI 导入推荐）
    id,name,dataType,description,defaultValue,unit,group,minValue,maxValue
    17952,A1_浮点数,DOUBLE,测试变量,20.0,,Group1,0,100
    17953,A1_整形,INT32,测试变量,0,,Group1,0,9999

格式 B: KingSCADA 工程导出（自动识别，GBK 编码）
    CSV_TAG_FILE_START
    ...
    MEM_DOUBLE_START
    ContainerType,TagID,TagName,Description,...,MaxValue,MinValue,InitialValue,...,EngineerUnits,...
    1,17952,A1_浮点数,...,100.0,0.0,20.0,...,None,...
    MEM_DOUBLE_END
    CSV_TAG_FILE_END

格式 C: 简易 CSV（utf-8）
    tag_name,alias,initial_value
    Tag_温度,temp,25.0
"""

import csv
import io
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class TagInfo:
    """单个 tag 的完整元数据"""
    tag_name: str              # KingSCADA 原始变量名
    tag_id: int = 0            # 运行时 TagID
    alias: str = ""            # Python 侧短别名
    data_type: str = ""        # 数据类型名，如 INT32 / DOUBLE / FLOAT / STRING / BOOL / DISC
    description: str = ""      # 变量描述
    default_value: str = ""    # 默认值
    unit: str = ""             # 工程单位
    group: str = ""            # 分组名称
    min_value: str = ""        # 下限
    max_value: str = ""        # 上限


# ── 编码检测 ────────────────────────────────────

_ENCODINGS = ["utf-8-sig", "gbk", "gb2312", "utf-8"]


def _read_text(path: str) -> str:
    """多编码尝试读取，返回解码后全文"""
    with open(path, "rb") as f:
        raw = f.read()
    for enc in _ENCODINGS:
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, UnicodeError):
            continue
    return raw.decode("gbk", errors="replace")


# ── 格式判断 ────────────────────────────────────

def _is_kingscada_export(text: str) -> bool:
    return "_START" in text[:4096] and "TagID" in text[:4096]


def _is_user_friendly(text: str) -> bool:
    """
    判断是否为用户友好格式 —— 表头包含 id,name,dataType
    """
    first_line = text.split("\n", 1)[0].lower()
    return "id" in first_line and "name" in first_line and "datatype" in first_line


# ── 格式 A：用户友好 CSV ─────────────────────────

def _parse_user_friendly(text: str) -> List[dict]:
    """解析用户友好 CSV"""
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ValueError("CSV is empty")
    return rows


# ── 格式 B：KingSCADA 导出 ────────────────────────

SECTION_NAMES = (
    "IO_DISC",   "IO_INT32",   "IO_FLOAT",   "IO_INT64",
    "IO_DOUBLE", "IO_STRING",
    "MEM_DISC",  "MEM_INT32",  "MEM_FLOAT",  "MEM_INT64",
    "MEM_DOUBLE","MEM_STRING",
    "REF_TAG",   "STRUCT_TAG",
)
_SECTION_SET = frozenset(SECTION_NAMES)

# 各分区 → 列索引映射
# 分区的列结构不同。关键列: 0=ContainerType, 1=TagID, 2=TagName, 3=Description
# numeric 分区额外: 4=MaxValue, 5=MinValue, 6=InitialValue, 7=Sensitivity, 8=EngineerUnits

_DISC_COLS  = {"tag_id": 1, "tag_name": 2, "description": 3,
               "min_value": -1, "max_value": -1, "default_value": -1, "unit": -1}
_NUMERIC_COLS = {"tag_id": 1, "tag_name": 2, "description": 3,
                 "max_value": 4, "min_value": 5, "default_value": 6, "unit": 8}
_STRING_COLS  = {"tag_id": 1, "tag_name": 2, "description": 3,
                 "default_value": 4, "unit": -1, "min_value": -1, "max_value": -1}

_SECTION_COL_MAP = {
    "IO_DISC":     _DISC_COLS,  "MEM_DISC":     _DISC_COLS,
    "IO_INT32":    _NUMERIC_COLS, "MEM_INT32":    _NUMERIC_COLS,
    "IO_FLOAT":    _NUMERIC_COLS, "MEM_FLOAT":    _NUMERIC_COLS,
    "IO_INT64":    _NUMERIC_COLS, "MEM_INT64":    _NUMERIC_COLS,
    "IO_DOUBLE":   _NUMERIC_COLS, "MEM_DOUBLE":   _NUMERIC_COLS,
    "IO_STRING":   _STRING_COLS,  "MEM_STRING":   _STRING_COLS,
    "REF_TAG":     _DISC_COLS,
    "STRUCT_TAG":  _DISC_COLS,
}

# 分区名 → 类型名缩写
_SECTION_TYPE_NAME = {
    "IO_DISC": "DISC",   "MEM_DISC": "DISC",
    "IO_INT32": "INT32", "MEM_INT32": "INT32",
    "IO_FLOAT": "FLOAT", "MEM_FLOAT": "FLOAT",
    "IO_INT64": "INT64", "MEM_INT64": "INT64",
    "IO_DOUBLE": "DOUBLE","MEM_DOUBLE": "DOUBLE",
    "IO_STRING":"STRING","MEM_STRING": "STRING",
    "REF_TAG": "REF",    "STRUCT_TAG": "STRUCT",
}


def _parse_kingscada(text: str) -> List[dict]:
    lines = text.splitlines()
    rows: List[dict] = []
    seen: set = set()

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        section = _match_section_start(line)
        if section:
            col_map = _SECTION_COL_MAP.get(section, _DISC_COLS)
            type_name = _SECTION_TYPE_NAME.get(section, "")

            i += 1
            if i < len(lines) and "TagID" in lines[i] and "TagName" in lines[i]:
                i += 1

            while i < len(lines):
                curr = lines[i].strip()
                if curr.startswith(section + "_END"):
                    i += 1; break
                if _match_section_start(curr):
                    break
                if not curr or all(c in (",", "\t") for c in curr):
                    i += 1; continue

                tag_data = _extract_tag_row_ex(curr, section, type_name, col_map)
                if tag_data:
                    name = tag_data["tag_name"]
                    if name not in seen:
                        seen.add(name)
                        rows.append(tag_data)
                i += 1
        else:
            i += 1
    return rows


def _match_section_start(line: str) -> Optional[str]:
    if line.endswith("_START") and line != "CSV_TAG_FILE_START":
        name = line[:-6]
        if name in _SECTION_SET:
            return name
    return None


def _safe_col(parts: List[str], idx: int, default: str = "") -> str:
    if idx < 0 or idx >= len(parts):
        return default
    return parts[idx].strip()


def _extract_tag_row_ex(line: str, section: str, type_name: str, col_map: dict) -> Optional[dict]:
    parts = line.split(",")
    if len(parts) < 3:
        return None

    container = parts[0].strip()
    if container and not container.isdigit():
        return None

    tag_id_str = _safe_col(parts, col_map["tag_id"])
    if not tag_id_str or not tag_id_str.isdigit():
        return None

    tag_name = _safe_col(parts, col_map["tag_name"])
    if not tag_name:
        return None

    return {
        "tag_name":      tag_name,
        "tag_id":        int(tag_id_str),
        "data_type":     type_name,
        "description":   _safe_col(parts, col_map.get("description", 3)),
        "default_value": _safe_col(parts, col_map.get("default_value", -1)),
        "unit":          _safe_col(parts, col_map.get("unit", -1)),
        "min_value":     _safe_col(parts, col_map.get("min_value", -1)),
        "max_value":     _safe_col(parts, col_map.get("max_value", -1)),
        "group":         "",
    }


# ── 格式 C：简易 CSV ─────────────────────────────

def _parse_simple(text: str) -> List[dict]:
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        raise ValueError("CSV is empty")
    if "tag_name" not in rows[0]:
        raise KeyError("Simple CSV must have a 'tag_name' column")
    return rows


# ── 公共 API ────────────────────────────────────

def parse_csv_metadata(csv_path: str) -> List[TagInfo]:
    """
    离线解析 CSV 文件，提取 tag 元数据（不需要连接 SCADA）

    Returns:
        List[TagInfo] — 按 tag_id 升序排列
    """
    text = _read_text(csv_path)

    if _is_kingscada_export(text):
        row_dicts = _parse_kingscada(text)
    elif _is_user_friendly(text):
        row_dicts = _parse_user_friendly(text)
    else:
        row_dicts = _parse_simple(text)

    if not row_dicts:
        raise ValueError(f"No valid tag rows found in: {csv_path}")

    tags = []
    for row in row_dicts:
        name = row.get("tag_name", "") or row.get("name", "")
        alias = row.get("alias", "") or name
        tid_str = row.get("tag_id", "") or row.get("id", "0")
        try:
            tid = int(tid_str) if tid_str else 0
        except ValueError:
            tid = 0

        # 数据类型统一：用户格式 dt="DOUBLE" → "DOUBLE"
        dt = row.get("data_type", "") or row.get("dataType", "")

        tags.append(TagInfo(
            tag_name=name,
            tag_id=tid,
            alias=alias.strip() or name,
            data_type=dt.upper() if dt else "",
            description=row.get("description", "") or row.get("desc", ""),
            default_value=row.get("default_value", "") or row.get("defaultValue", ""),
            unit=row.get("unit", "") or row.get("EngineerUnits", ""),
            group=row.get("group", ""),
            min_value=row.get("min_value", "") or row.get("minValue", ""),
            max_value=row.get("max_value", "") or row.get("maxValue", ""),
        ))

    tags.sort(key=lambda t: t.tag_id)
    return tags


def load_tags(client, csv_path: str) -> Dict[str, TagInfo]:
    """
    从 CSV 加载 tag 并通过 DLL 一次性批量解析全部 TagID

    Args:
        client: 已连接的 KingScadaClient
        csv_path: CSV 文件路径

    Returns:
        dict[str, TagInfo] — key 为 alias
    """

    tags_list = parse_csv_metadata(csv_path)

    # 对 ID=0 的 tag（无预设 ID），通过 DLL 按名称解析
    need_resolve = [t for t in tags_list if t.tag_id == 0]
    if need_resolve:
        name_id_map = client.get_tag_ids([t.tag_name for t in need_resolve])
        for t in need_resolve:
            t.tag_id = name_id_map[t.tag_name]

    # 按 tag_id 排序
    tags_list.sort(key=lambda t: t.tag_id)

    tags: Dict[str, TagInfo] = {}
    for t in tags_list:
        alias = t.alias or t.tag_name
        if alias in tags:
            raise ValueError(f"Duplicate alias: {alias}")
        tags[alias] = t
    return tags
