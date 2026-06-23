"""
demo_ceshi.py — KingSCADA 批量 TagID 读写演示

支持两种 CSV:
  A) 简易 CSV:  tag_name,alias,initial_value
  B) KingSCADA 工程导出:  自动识别 _START/_END 分区

流程:
  1. 连接 SCADA（参数从 config.py 读取）
  2. 从 CSV 加载 → 批量解析 TagID（只查一次）
  3. 循环 4 轮写入 + 读取，全部按 ID 操作
"""

import time
from kingscada import KingScadaClient
from config import SCADA_CONFIG
from tag_loader import load_tags

# ── 1. 连接 ────────────────────────────────────
client = KingScadaClient(**SCADA_CONFIG)

try:
    client.connect()
    if not client.is_connected():
        raise RuntimeError("KingSCADA 连接失败")

    print("Connected =", client.is_connected())

    # ── 2. 从 CSV 加载，一次性解析全部 TagID ──
    all_tags = load_tags(client, "tags.csv")
    print(f"\nLoaded {len(all_tags)} tags from tags.csv")

    # ── 3. 取前 5 个 tag 演示 ──
    demo_aliases = list(all_tags.keys())[:5]
    demo_tags = {k: all_tags[k] for k in demo_aliases}

    for alias, info in demo_tags.items():
        print(f"  {alias:30s}  tag_id={info.tag_id:>6}  type={info.data_type}")

    tag_ids = [info.tag_id for info in demo_tags.values()]
    aliases = [info.alias for info in demo_tags.values()]

    print(f"\n=== 批量按 TagID 读写 ({len(tag_ids)} tags × 4 轮) ===")

    for i in range(4):
        id_value_pairs = [
            (tid, 100.0 + i * 10 + j)
            for j, tid in enumerate(tag_ids)
        ]

        try:
            client.write_tags_by_id(id_value_pairs)
        except RuntimeError as e:
            print(f"  写入警告: {e}")
            break

        time.sleep(0.3)

        results = client.read_tags_by_id(tag_ids)
        line = ", ".join(
            f"{alias}={r.get('value')}"
            for alias, r in zip(aliases, results)
        )
        print(f"  第{i + 1}轮: {line}")

finally:
    client.disconnect()
    print("\nDone.")
