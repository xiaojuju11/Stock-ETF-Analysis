"""Read public daily prices. Keep staged inputs local so a failed symbol can be retried."""

import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from .universe import META

ZONE = ZoneInfo("Asia/Shanghai")
ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "data"
START = "20220101"


def now():
    return datetime.now(ZONE)


def last_close():
    n = now()
    return (n.date() - timedelta(days=int(n.hour < 18))).strftime("%Y%m%d")


def prices(symbol, end, adjust, via_ak=False):
    import os

    if via_ak or os.getenv("MARKET_FEED") == "akshare":
        import akshare as ak

        data = ak.stock_zh_a_hist_tx(symbol, START, end, adjust)
        return data.rename(columns={"date": "day", "close": "price"})[
            ["day", "price", "volume"]
        ]
    import requests

    rows = []
    until = datetime.strptime(end, "%Y%m%d").date()
    with requests.Session() as session:
        for year in range(int(START[:4]), until.year + 1, 2):
            last = min(until.isoformat(), f"{year + 1}-12-31")
            param = f"{symbol},day,{year}-01-01,{last},640,{adjust}"
            res = session.get(
                "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get",
                params={"param": param},
                timeout=12,
            )
            res.raise_for_status()
            data = res.json()["data"][symbol]
            candles = data.get(adjust + "day", data.get("day"))
            if not candles and rows and year == until.year and until.month == 1:
                continue
            if not candles:
                raise ValueError("empty time range " + str(year))
            rows.extend(
                (
                    x[0],
                    float(x[2]),
                    float(x[5]) * (1 if symbol.startswith("sh688") else 100),
                )
                for x in candles
            )
            time.sleep(0.22)
    return pd.DataFrame(rows, columns=["day", "price", "volume"])


def read_pair(code, kind, end, via_ak):
    import os

    symbol = ("sh" if code[0] in "56" or kind == "指数" else "sz") + code
    df = prices(symbol, end, "", via_ak)
    if kind == "指数":
        df["adj"] = df.price
    else:
        adjusted = prices(symbol, end, "hfq", via_ak)
        df = df.merge(
            adjusted[["day", "price"]].rename(columns={"price": "adj"}),
            on="day",
            how="left",
            validate="many_to_one",
        )
    provider = (
        "AKShare / stock_zh_a_hist_tx"
        if via_ak or os.getenv("MARKET_FEED") == "akshare"
        else "腾讯证券 / fqkline"
    )
    df["day"] = pd.to_datetime(df.day).dt.strftime("%Y-%m-%d")
    if df.empty or not df.adj.notna().any():
        raise ValueError("行情为空")
    df["code"] = code
    df["source"] = provider
    df["fetched"] = now().isoformat(timespec="seconds")
    return df


def fetch(code, kind, end):
    import requests

    try:
        return read_pair(code, kind, end, False)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return read_pair(code, kind, end, True)


def collect(end=None, progress=print, directory=STORE, reader=fetch, meta=None):
    end = end or last_close()
    import os

    target_meta = meta if meta is not None else META
    stage = (
        directory / ("ak" if os.getenv("MARKET_FEED") == "akshare" else "tencent") / end
    )
    stage.mkdir(exist_ok=True, parents=True)
    errors = []
    frames = []
    for row in target_meta.itertuples():
        path = stage / (row.code + ".csv")
        for attempt in range(3):
            try:
                if path.exists():
                    df = pd.read_csv(path, dtype={"code": str})
                else:
                    df = reader(row.code, row.kind, end)
                    tmp = path.with_suffix(".part")
                    df.to_csv(tmp, index=False)
                    tmp.replace(path)
                frames.append(df)
                progress(f"{row.code} {row.name} {len(df)} 行 {df.day.max()}")
                break
            except Exception as e:  # noqa: BLE001 - record per-symbol fetch error and retry up to 3 attempts
                msg = f"{row.code} {type(e).__name__} {str(e)[:90]}"
                progress(msg)
                if attempt == 2:
                    errors.append(msg)
                else:
                    time.sleep(1 + attempt)
    if errors:
        raise RuntimeError("采集未完成，保留已有快照。" + " / ".join(errors))
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    print(collect().groupby("code").day.agg(["min", "max", "size"]))
