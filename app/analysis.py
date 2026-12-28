"""Metrics use adjusted prices, decimal returns and a common trading calendar."""

import numpy as np
import pandas as pd

from .universe import META

SCALE = np.sqrt(252)


def prepare(raw, meta=None):
    target_meta = meta if meta is not None else META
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
    q = q[valid].merge(target_meta, how="left", on="code", validate="many_to_one")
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
    if q.empty:
        return pd.DataFrame(
            columns=["sector", "kind", "code", "n", "gain", "draw", "vol", "year"]
        )
    q = q.sort_values(["code", "day"])
    rows = []
    for year, block in [("全部", q), *q.groupby(q.day.str[:4])]:
        cal = block.day.nunique()
        records = []
        for (sector, kind, code), series in block.groupby(["sector", "kind", "code"]):
            p = series.adj
            records.append(
                {
                    "sector": sector,
                    "kind": kind,
                    "code": code,
                    "n": len(p),
                    "gain": p.iloc[-1] / p.iloc[0] - 1,
                    "draw": (1 - p / p.cummax()).max() if len(p) == cal else np.nan,
                    "vol": series.ret.iloc[1:].std() * SCALE,
                    "year": year,
                }
            )
        rows.append(pd.DataFrame(records))
    return pd.concat(rows, ignore_index=True)


def _finite_list(series):
    return [None if pd.isna(v) else float(v) for v in series]


def compare(q, codes, history=None, sessions=None):
    """Use common endpoints and identical consecutive sessions for volatility."""
    full = q.pivot(index="day", columns="code", values="adj").reindex(columns=codes)
    if sessions is None:
        sessions = full.index
    else:
        sessions = pd.Index(sessions, name="day")
        full = full.reindex(sessions)
    common = full.dropna()
    if len(common) < 2:
        raise ValueError("有效共同交易日不足两个，请扩大日期范围")
    p = full.loc[common.index[0] : common.index[-1]]
    nav = p / p.iloc[0] * 100
    draw = (1 - nav / nav.cummax()) * 100
    full_ret = p.pct_change(fill_method=None)
    ret = full_ret.dropna()
    src = history if history is not None else q
    hist_wide = (
        src.pivot(index="day", columns="code", values="adj")
        .reindex(columns=codes)
        .sort_index()
    )
    hist_wide = hist_wide.reindex(hist_wide.index.union(sessions))
    if "vol30" in q.columns:
        vol_wide = (
            q.pivot(index="day", columns="code", values="vol30")
            .reindex(index=p.index, columns=codes)
            * 100
        )
    else:
        vol_wide = (
            hist_wide.pct_change(fill_method=None)
            .rolling(30)
            .std()
            .reindex(index=p.index, columns=codes)
            * SCALE
            * 100
        )

    end_day = p.index[-1]
    month_floor = end_day[:7] + "-01"
    prev_month_floor = (
        pd.Timestamp(month_floor) - pd.DateOffset(months=1)
    ).strftime("%Y-%m-%d")
    yoy_target = (pd.Timestamp(end_day) - pd.DateOffset(years=1)).strftime("%Y-%m-%d")
    yoy_floor = (
        pd.Timestamp(end_day) - pd.DateOffset(years=1) - pd.Timedelta(days=31)
    ).strftime("%Y-%m-%d")

    etf_code = codes[0]
    # Keep missing trading days as NaN so incomplete rolling windows stay blank.
    etf_hist = hist_wide[etf_code]
    etf_base = p[etf_code].iloc[0]
    ma = {
        "ma7": _finite_list(
            (etf_hist.rolling(7).mean() / etf_base * 100).reindex(p.index)
        ),
        "ma30": _finite_list(
            (etf_hist.rolling(30).mean() / etf_base * 100).reindex(p.index)
        ),
    }

    measures = []
    for code in codes:
        sub = q[q.code == code]
        missing = int(p[code].isna().sum())
        series = hist_wide[code].dropna().sort_index()
        series = series[series.index <= end_day]
        end_val = series.loc[end_day] if end_day in series.index else np.nan
        prev_month = series[
            (series.index < month_floor) & (series.index >= prev_month_floor)
        ]
        mom = (
            float((end_val / prev_month.iloc[-1] - 1) * 100)
            if pd.notna(end_val) and not prev_month.empty
            else None
        )
        yoy_candidates = series[(series.index <= yoy_target) & (series.index >= yoy_floor)]
        yoy = (
            float((end_val / yoy_candidates.iloc[-1] - 1) * 100)
            if pd.notna(end_val) and not yoy_candidates.empty
            else None
        )
        measures.append(
            {
                "code": code,
                "name": sub.name.iloc[0],
                "kind": sub.kind.iloc[0],
                "gain": float(nav[code].iloc[-1] - 100),
                "vol": float(ret[code].std() * SCALE * 100),
                "draw": None if missing else float(draw[code].max()),
                "missing": missing,
                "last": float(sub[sub.day == end_day].price.iloc[0]),
                "daily": float(sub[sub.day == end_day].ret.iloc[0] * 100)
                if pd.notna(sub[sub.day == end_day].ret.iloc[0])
                else None,
                "mom": mom,
                "yoy": yoy,
            }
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
        nav={code: _finite_list(nav[code]) for code in codes},
        draw={code: _finite_list(draw[code]) for code in codes},
        vol={code: _finite_list(vol_wide[code]) for code in codes},
        ma=ma,
        **trends,
    )


def backtest(q, stocks, etf, sessions=None):
    """Equal-weight buy at common start, rebalance at prior month-end, gross of costs."""
    prices = (
        q.pivot(index="day", columns="code", values="adj")
        .reindex(columns=stocks + [etf])
    )
    if sessions is not None:
        prices = prices.reindex(sessions)
    wide = prices.dropna()
    if len(wide) < 2:
        return {}
    equity = 100.0
    last_day = wide.index[-1]
    month_ends = set(wide.groupby(wide.index.str[:7]).tail(1).index) - {last_day}
    matrix = wide[stocks].to_numpy(dtype=float)
    n_stocks = len(stocks)
    holdings = None
    path = []
    for day, current in zip(wide.index, matrix):
        if holdings is not None:
            equity = float(holdings @ current)
        path.append(equity)
        if holdings is None or day in month_ends:
            holdings = equity / n_stocks / current

    etf_path = (wide[etf] / wide[etf].iloc[0] * 100).tolist()
    b_series = pd.Series(path)
    e_series = pd.Series(etf_path)
    # Keep the common-date valuation path, but never count a multi-session
    # move as one daily return. Annual growth uses elapsed trading sessions.
    calendar = prices.loc[wide.index[0] : wide.index[-1]].index
    daily = pd.DataFrame({"basket": path, "etf": etf_path}, index=wide.index)
    daily = daily.reindex(calendar).pct_change(fill_method=None).dropna()
    b_ret, e_ret = daily["basket"], daily["etf"]
    steps = len(calendar) - 1
    b_vol = float(b_ret.std() * SCALE * 100) if len(b_ret) > 1 else None
    e_vol = float(e_ret.std() * SCALE * 100) if len(e_ret) > 1 else None
    b_ann = ((path[-1] / 100.0) ** (252 / steps) - 1) * 100 if path[-1] > 0 else None
    e_ann = (
        ((etf_path[-1] / 100.0) ** (252 / steps) - 1) * 100
        if etf_path[-1] > 0
        else None
    )
    b_draw = float(((1 - b_series / b_series.cummax()) * 100).max())
    e_draw = float(((1 - e_series / e_series.cummax()) * 100).max())
    b_gain = float(path[-1] - 100.0)
    e_gain = float(etf_path[-1] - 100.0)
    summary = {
        "days": len(wide),
        "basket_gain": b_gain,
        "etf_gain": e_gain,
        "excess": b_gain - e_gain,
        "basket_vol": b_vol,
        "etf_vol": e_vol,
        "basket_draw": b_draw,
        "etf_draw": e_draw,
        "basket_ratio": (
            float(b_ann / b_vol) if b_ann is not None and b_vol and b_vol > 0 else None
        ),
        "etf_ratio": (
            float(e_ann / e_vol) if e_ann is not None and e_vol and e_vol > 0 else None
        ),
    }
    return {
        "day": list(wide.index),
        "basket": path,
        "etf": etf_path,
        "summary": summary,
    }
