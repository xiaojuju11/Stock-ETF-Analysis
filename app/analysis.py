"""Metrics use adjusted prices, decimal returns and a common trading calendar."""

import numpy as np
import pandas as pd

from .universe import META

SCALE = np.sqrt(252)


def prepare(raw):
    q = raw.copy()
    keys = ["code", "day"]
    ids = ["price", "volume", "adj"]
    q.day = pd.to_datetime(q.day, errors="coerce").dt.strftime("%Y-%m-%d")
    q[ids] = q[ids].apply(pd.to_numeric, errors="coerce")
    q = q.drop_duplicates(keys + ids)
    stats = {"input": len(raw), "duplicates": len(raw) - len(q)}
    conflict = q.duplicated(keys, keep=False)
    stats["conflict"] = int(conflict.sum())
    q = q[~conflict]
    valid = (
        q.day.notna()
        & (q.price > 0)
        & (q.adj > 0)
        & (q.volume >= 0)
        & np.isfinite(q[ids]).all(axis=1)
    )
    stats["invalid"] = int((~valid).sum())
    q = q[valid].merge(META, how="left", on="code", validate="many_to_one")
    stats["unknown"] = int(q.name.isna().sum())
    q = q[q.name.notna()].sort_values(keys)
    # Preserve gaps in both the return and the subsequent rolling window.
    prices = q.pivot(index="day", columns="code", values="adj")
    returns = prices.pct_change(fill_method=None)
    for key, wide in [
        ("ret", returns),
        ("vol7", returns.rolling(7).std() * SCALE),
        ("vol30", returns.rolling(30).std() * SCALE),
    ]:
        q[key] = wide.to_numpy()[
            wide.index.get_indexer(q.day), wide.columns.get_indexer(q.code)
        ]
    q["flag"] = np.select(
        [
            q.ret.abs() > 0.10,
            q.ret.isna() & (q.day != prices.index.min()),
            q.volume == 0,
        ],
        ["大幅波动", "前序缺口", "零成交"],
        default="正常",
    )
    stats.update(
        clean=len(q),
        sessions=len(prices),
        symbols=len(prices.columns),
        missing=int(prices.isna().sum().sum()),
        extreme=int((q.ret.abs() > 0.10).sum()),
        first=prices.index.min(),
        last=prices.index.max(),
    )
    stats["by_code"] = {
        code: {"missing": int(n), "large": int((returns[code].abs() > 0.1).sum())}
        for code, n in prices.isna().sum().items()
    }
    return q, stats


def aggregate(q):
    rows = []
    for year, block in [("全部", q), *q.groupby(q.day.str[:4])]:
        g = block.groupby(["sector", "kind", "code"])
        result = g.agg(
            n=("adj", "size"), first=("adj", "first"), last=("adj", "last")
        ).reset_index()
        result["gain"] = result["last"] / result["first"] - 1
        cal = block.day.nunique()
        for key, series in g:
            code = key[-1]
            p = series.adj
            result.loc[result.code == code, "draw"] = (
                (1 - p / p.cummax()).max() if len(p) == cal else np.nan
            )
            result.loc[result.code == code, "vol"] = series.ret.iloc[1:].std() * SCALE
        result["year"] = year
        rows.append(result.drop(columns=["first", "last"]))
    return pd.concat(rows, ignore_index=True)


def compare(q, codes):
    """Use common endpoints and identical consecutive sessions for volatility."""
    full = q.pivot(index="day", columns="code", values="adj").reindex(columns=codes)
    common = full.dropna()
    if len(common) < 2:
        raise ValueError("有效共同交易日不足两个，请扩大日期范围")
    p = full.loc[common.index[0] : common.index[-1]]
    nav = p / p.iloc[0] * 100
    draw = (1 - nav / nav.cummax()) * 100
    ret = p.pct_change(fill_method=None).dropna()
    daily_vol = ret.reindex(p.index).rolling(30).std() * SCALE * 100
    measures = []
    for code in codes:
        sub = q[q.code == code]
        missing = int(p[code].isna().sum())
        measures.append(
            dict(
                code=code,
                name=sub.name.iloc[0],
                kind=sub.kind.iloc[0],
                gain=nav[code].iloc[-1] - 100,
                vol=ret[code].std() * SCALE * 100,
                draw=None if missing else draw[code].max(),
                missing=missing,
                last=sub[sub.day == p.index[-1]].price.iloc[0],
                daily=sub[sub.day == p.index[-1]].ret.iloc[0] * 100,
            )
        )
    trends = {}
    dated = nav.copy()
    dated.index = pd.to_datetime(dated.index)
    for period, key in [("W-FRI", "week"), ("ME", "month")]:
        # Use actual session dates, even for an unfinished week or month.
        ends = dated.groupby(pd.Grouper(freq=period)).tail(1)
        ends.index = ends.index.strftime("%Y-%m-%d")
        trends[key] = ends.reset_index().to_dict("records")
    return dict(
        metrics=measures,
        common=len(common),
        pairs=len(ret),
        days=list(p.index),
        nav=nav.to_dict("list"),
        draw=draw.to_dict("list"),
        vol=daily_vol.to_dict("list"),
        **trends,
    )


def backtest(q, stocks, etf):
    """Equal-weight buy at common start, rebalance at prior month-end, gross of costs."""
    wide = q.pivot(index="day", columns="code", values="adj")[stocks + [etf]]
    wide = wide.dropna()
    if len(wide) < 2:
        return {}
    equity = 100.0
    month_ends = set(wide.groupby(wide.index.str[:7]).tail(1).index)
    holdings = None
    path = []
    for day, row in wide.iterrows():
        current = row[stocks].to_numpy()
        if holdings is not None:
            equity = float(holdings @ current)
        path.append(equity)
        if holdings is None or day in month_ends:
            holdings = equity / len(stocks) / current

    return dict(
        day=list(wide.index),
        basket=path,
        etf=(wide[etf] / wide[etf].iloc[0] * 100).tolist(),
    )
