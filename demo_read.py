# """
# demo_read.py — KingSCADA 批量 TagID 读写（tag 来源 = CSV）

# 支持两种 CSV:
#   A) 简易 CSV:  tag_name,alias,initial_value
#   B) KingSCADA 工程导出:  自动识别 _START/_END 分区，提取 TagName + TagID

# 流程:
#   1. 连接 SCADA
#   2. 从 CSV 加载 → 批量解析 TagID（只查一次）
#   3. 循环 4 轮写入 + 读取，全部按 ID 操作
# """

import time
from kingscada import KingScadaClient
from tag_loader import load_tags

# ── 1. 连接kingscada服务器 ────────────────────────────────────

client = KingScadaClient(
    dll_path=r"E:\KingSCADA3.53\SDK\API\实时库\kxTVAPI.dll",
    server="192.168.254.249",
    port="8800",
    user="KVAdministrator",
    password="F93E1D6FA158C4D2153BC7F4B36CCD86"
)

# ── 2. 判断连接状态，若未连接则抛出异常 ────────────────────────────────────

try:
    client.connect()

    if not client.is_connected():
        raise RuntimeError("KingSCADA 连接失败")

    print("Connected =", client.is_connected())

#── 3. 从 CSV 加载，一次性解析全部 TagID ──

    all_tags = load_tags(client, "tags.csv")
    print(f"\nLoaded {len(all_tags)} tags from tags.csv")

    demo_aliases = list(all_tags.keys())[:5]
    demo_tags = {k: all_tags[k] for k in demo_aliases}

    for alias, info in demo_tags.items():
        print(f"  {alias:30s}  tag_id={info.tag_id:>6}  type={info.tag_type}")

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
