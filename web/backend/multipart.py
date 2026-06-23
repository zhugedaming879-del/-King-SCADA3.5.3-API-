"""
web/backend/multipart.py — multipart/form-data 解析器

纯标准库实现，支持多文件/多字段解析，带错误日志。
"""
import logging
import tempfile
import os
from typing import Dict, List, Tuple, Optional

logger = logging.getLogger("scada.multipart")


def parse_multipart(content_type: str, body: bytes) -> Dict[str, List[Tuple[str, bytes]]]:
    """
    解析 multipart/form-data body。

    Args:
        content_type: HTTP Content-Type header (含 boundary)
        body: 原始请求体 bytes

    Returns:
        {field_name: [(filename, content_bytes), ...]}
        - 文件字段: filename 为非空字符串
        - 普通字段: filename 为空字符串
    """
    boundary = _extract_boundary(content_type)
    if not boundary:
        logger.warning("multipart: 无法提取 boundary")
        return {}

    boundary_bytes = b"--" + boundary.encode("utf-8")
    # 按 boundary 分割（去除首尾的 preamble 和 epilogue）
    parts = body.split(boundary_bytes)[1:-1]
    result: Dict[str, List[Tuple[str, bytes]]] = {}

    for part in parts:
        if not part or part == b"--\r\n" or part == b"--":
            continue
        # 去掉 leading \r\n
        if part.startswith(b"\r\n"):
            part = part[2:]
        # 分离 header 和 body
        if b"\r\n\r\n" in part:
            header_raw, content = part.split(b"\r\n\r\n", 1)
        elif b"\n\n" in part:
            header_raw, content = part.split(b"\n\n", 1)
        else:
            continue

        # 去掉 trailing \r\n
        content = content.rstrip(b"\r\n")

        header_str = header_raw.decode("utf-8", errors="replace")
        field_name = _extract_header(header_str, "name")
        filename = _extract_header(header_str, "filename")

        if not field_name:
            logger.debug("multipart: 跳过无名 field")
            continue

        if field_name not in result:
            result[field_name] = []
        result[field_name].append((filename or "", content))

    return result


def extract_file(result: dict, field_name: str = "file") -> Optional[Tuple[str, bytes]]:
    """
    从解析结果中提取第一个匹配字段的文件。

    Returns:
        (filename, content) 或 None
    """
    entries = result.get(field_name, [])
    for filename, content in entries:
        if filename and content:
            return (filename, content)
    return None


def save_to_temp(content: bytes, suffix: str = ".csv") -> Optional[str]:
    """将 bytes 内容写入临时文件并返回路径"""
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(content)
            return tmp.name
    except Exception as e:
        logger.exception("multipart: 临时文件写入失败")
        return None


def _extract_boundary(content_type: str) -> Optional[str]:
    """从 Content-Type 中提取 boundary 值"""
    for part in content_type.split(";"):
        kv = part.strip()
        if kv.lower().startswith("boundary="):
            boundary = kv.split("=", 1)[1].strip()
            if boundary.startswith('"') and boundary.endswith('"'):
                boundary = boundary[1:-1]
            return boundary
    return None


def _extract_header(header_block: str, name: str) -> Optional[str]:
    """从 header 块中提取指定参数的值"""
    # 先从 Content-Disposition 行中找
    for line in header_block.split("\r\n"):
        if "Content-Disposition" in line:
            for part in line.split(";"):
                kv = part.strip()
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    if k.strip().lower() == name.lower():
                        val = v.strip()
                        if val.startswith('"') and val.endswith('"'):
                            val = val[1:-1]
                        return val
    return None
