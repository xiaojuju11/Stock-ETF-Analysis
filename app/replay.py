"""Explicitly labelled offline fixture. Never combine it with market records."""

import numpy as np
import pandas as pd

from .source import now
from .universe import META


def replay(periods=900):
    rng = np.random.default_rng(42)
    dates = pd.bdate_range("2022-01-04", periods=periods).strftime("%Y-%m-%d")
    market = rng.normal(0.0002, 0.007, periods)
    frames = []
    for i, row in enumerate(META.itertuples()):
        if i % 4 == 0:
            industry = market + rng.normal(0.0001, 0.006, periods)
        noise = rng.normal(0, 0.003 if row.kind == "ETF" else 0.012, periods)
        ret = industry + noise if row.kind != "指数" else market
        p = (1 if row.kind == "ETF" else 50) * np.exp(ret.cumsum())
        frames.append(
            pd.DataFrame(
                {
                    "day": dates,
                    "price": p,
                    "volume": rng.integers(1e6, 2e7, periods),
                    "adj": p,
                    "code": row.code,
                    "source": "模拟回放 / seed 42",
                    "fetched": now().isoformat(timespec="seconds"),
                }
            )
        )
    return pd.concat(frames, ignore_index=True)
