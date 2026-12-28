"""Dirty-data fault-injection verification against real Snapshot #3 (read-only on market.db).

Injects controlled duplicates, key conflicts, invalid values, unknown codes,
missing gaps, and an extreme return (>10%), then runs app.analysis.prepare()
and prints the exact audit log before/after comparison without touching any DB.
"""

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.analysis import prepare
from app.pipeline import cleaning_logs


def load_real_raw(run=3):
    db_file = ROOT / "data" / "market.db"
    con = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
    try:
        return pd.read_sql(
            "SELECT code,day,price,volume,adj,source,fetched FROM raw_quotes WHERE run=? ORDER BY code,day",
            con,
            params=(run,),
        )
    finally:
        con.close()


def inject_dirty(raw):
    df = raw.copy()
    # 1. Exact duplicate rows (5 rows)
    dup_rows = df.iloc[:5].copy()

    # 2. Key-conflict rows: same (code, day) with conflicting price (2 pairs = 4 affected rows)
    c1 = df[(df.code == "600036") & (df.day == df[df.code == "600036"].day.iloc[10])].copy()
    c1["price"] = c1["price"] * 1.05
    c2 = df[(df.code == "512800") & (df.day == df[df.code == "512800"].day.iloc[20])].copy()
    c2["adj"] = c2["adj"] * 0.96

    # 3. Invalid rows on distinct dates: non-positive price, NaN adj, negative volume (3 rows)
    inv_price = df.iloc[100:101].copy()
    inv_price["day"] = "2026-12-26"
    inv_price["price"] = -12.3
    inv_adj = df.iloc[101:102].copy()
    inv_adj["day"] = "2026-12-27"
    inv_adj["adj"] = np.nan
    inv_vol = df.iloc[102:103].copy()
    inv_vol["day"] = "2026-12-28"
    inv_vol["volume"] = -500.0

    # 4. Unknown instrument codes (2 rows)
    unk = df.iloc[:2].copy()
    unk["code"] = ["999998", "999999"]
    unk["day"] = "2026-12-26"

    # 5. Artificial missing gap: drop 2 trading days of 600519 (creates 2 extra missing matrix slots)
    m_days = df[df.code == "600519"].day.sort_values().iloc[50:52].tolist()
    df = df[~((df.code == "600519") & (df.day.isin(m_days)))]

    # 6. Artificial extreme swing (+15% spike on 601398 creates +15% up AND -13.04% return next day = 2 swings)
    target_idx = df[(df.code == "601398")].index[60]
    df.loc[target_idx, "adj"] = df.loc[target_idx - 1, "adj"] * 1.15
    df.loc[target_idx, "price"] = df.loc[target_idx, "price"] * 1.15

    # Shuffle row order completely to verify order-independent cleaning
    dirty = pd.concat(
        [df, dup_rows, c1, c2, inv_price, inv_adj, inv_vol, unk], ignore_index=True
    ).sample(frac=1.0, random_state=42).reset_index(drop=True)

    manifest = {
        "dropped_for_gap": 2,
        "exact_duplicates": len(dup_rows),
        "conflict_rows_total": 4,  # 2 original + 2 conflicting copies
        "invalid_rows": 3,
        "unknown_codes": len(unk),
        "extreme_added": 2,  # +15% jump on day t, and -13.04% reversion on day t+1
    }
    return dirty, manifest


def main():
    raw = load_real_raw(run=3)
    _, q_before = prepare(raw)
    dirty, m = inject_dirty(raw)
    clean_after, q_after = prepare(dirty)

    print("=== 原始真实快照 #3 清洗日志（对照组） ===")
    for line in cleaning_logs(q_before):
        print(line)

    print("\n=== 注入脏数据 + 随机打乱行序后清单（实验组） ===")
    print(
        f"基准行数 {len(raw)} - 人工挖缺 {m['dropped_for_gap']} "
        f"+ 精确重复 {m['exact_duplicates']} + 冲突副本 2 "
        f"+ 无效值 {m['invalid_rows']} + 未知代码 {m['unknown_codes']} "
        f"= 输入脏数据 {len(dirty)} 行（另注入 1 条 +15% 单日大幅波动，全表随机打乱）"
    )

    print("\n=== prepare() 实际清洗输出日志（实验组） ===")
    for line in cleaning_logs(q_after):
        print(line)

    # Strict assertions verifying 100% accuracy
    assert q_after["input"] == len(dirty)
    assert q_after["duplicates"] == m["exact_duplicates"]
    assert q_after["conflict"] == m["conflict_rows_total"]
    assert q_after["invalid"] == m["invalid_rows"]
    assert q_after["unknown"] == m["unknown_codes"]
    assert q_after["extreme"] == q_before["extreme"] + m["extreme_added"]
    assert q_after["by_code"]["600519"]["missing"] == q_before["by_code"]["600519"]["missing"] + m["dropped_for_gap"]
    assert q_after["clean"] == len(clean_after)
    print("\n[断言通过] 全部 6 类脏数据检测、删除、隔离、缺口留空与异常保留 100% 精确匹配！")


if __name__ == "__main__":
    main()
