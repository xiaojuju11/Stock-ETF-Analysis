"""Cross-industry comparisons and calendar-month results."""

import pandas as pd

from .analysis import SCALE


def cross_section(frame, start, end):
    """Sample all industries at the same endpoints with a single return mask."""
    meta = frame.drop_duplicates("code").set_index("code")
    p = frame[frame.day.between(start, end)].pivot(
        index="day", columns="code", values="adj"
    )
    p = p.reindex(columns=meta.index)
    matched = p.dropna()
    if len(matched) < 2:
        return None
    a, b = matched.index[0], matched.index[-1]
    gain = (p.loc[b] / p.loc[a] - 1) * 100
    daily = p.loc[a:b].pct_change(fill_method=None).dropna()
    vol = daily.std() * SCALE * 100
    values = meta[["sector", "kind"]].assign(gain=gain, vol=vol)
    groups = values.groupby(["sector", "kind"]).agg(
        gain=("gain", "median"), vol=("vol", "median"), n=("gain", "count")
    )
    rows = []
    for sector in sorted(values.sector.unique()):
        stock = groups.loc[(sector, "股票")]
        etf = groups.loc[(sector, "ETF")]
        rows.append(
            {
                "sector": sector,
                "stock": stock.gain,
                "etf": etf.gain,
                "delta": stock.gain - etf.gain,
                "stock_vol": stock.vol,
                "etf_vol": etf.vol,
            }
        )
    rows.sort(key=lambda r: r["delta"], reverse=True)
    return {"first": a, "last": b, "observations": len(daily), "rows": rows}


def seasonal(frame):
    """Mean of ETF month-end returns by calendar month, omitting the two boundary months."""
    etfs = frame[frame.kind == "ETF"]
    all_months = sorted(frame.day.str[:7].unique())
    prices = etfs.pivot(index="day", columns="sector", values="adj")
    price_dates = frame.groupby(frame.day.str[:7]).day.max()
    month = (
        prices.reindex(price_dates.to_list()).pct_change(fill_method=None).iloc[1:-1]
        * 100
    )
    if len(all_months) < 3:
        return []
    month.index = pd.to_datetime(month.index).month
    output = []
    for sector in month.columns:
        summary = (
            month[sector].groupby(level=0).agg(["mean", "count"]).reindex(range(1, 13))
        )
        output.append(
            {
                "sector": sector,
                "means": summary["mean"].tolist(),
                "counts": summary["count"].fillna(0).astype(int).tolist(),
            }
        )
    return output
