"""Pooled, chronological evaluation of five-session volatility in percentage points."""

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor, ExtraTreesRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .analysis import SCALE

FEATURES = ["vol5", "vol10", "vol20", "lag", "momentum", "relative_volume"]
FEATURE_LABELS = {
    "vol5": "5日波动率",
    "vol10": "10日波动率",
    "vol20": "20日波动率",
    "lag": "当日收益率",
    "momentum": "10日动量",
    "relative_volume": "相对成交量",
}
METHODS = ["历史基线", "岭回归", "随机森林", "梯度提升"]


def extract_importance(model):
    if model is None:
        return []
    estimator = model.steps[-1][1] if hasattr(model, "steps") else model
    if hasattr(estimator, "feature_importances_"):
        raw = np.abs(np.asarray(estimator.feature_importances_, dtype=float))
    elif hasattr(estimator, "coef_"):
        raw = np.abs(np.asarray(estimator.coef_, dtype=float).ravel())
    else:
        return []
    total = float(raw.sum())
    weights = (raw / total * 100.0) if total > 0 else np.zeros_like(raw)
    items = [
        {"feature": f, "label": FEATURE_LABELS[f], "weight": round(float(w), 2)}
        for f, w in zip(FEATURES, weights)
    ]
    items.sort(key=lambda item: item["weight"], reverse=True)
    return items


def features(q):
    days = pd.Index(sorted(q.day.unique()), name="day")
    rows = []
    for code, part in q[q.kind != "指数"].groupby("code"):
        part = part.set_index("day").reindex(days)
        r = part.ret
        x = pd.DataFrame(index=days)
        for k in (5, 10, 20):
            x[f"vol{k}"] = r.rolling(k).std() * SCALE * 100
        x["lag"] = r
        x["momentum"] = part.adj.pct_change(10, fill_method=None)
        x["relative_volume"] = part.volume / part.volume.rolling(10).mean().replace(
            0, np.nan
        )
        x["actual"] = x.vol5.shift(-5)
        x["target_end"] = days.to_series().shift(-5)
        x["code"] = code
        rows.append(x.dropna(subset=FEATURES).reset_index())
    return pd.concat(rows, ignore_index=True), days


def score(group):
    delta = group.prediction - group.actual
    return {
        "mae": float(delta.abs().mean()),
        "rmse": float(np.sqrt((delta**2).mean())),
        "n": len(group),
    }


def train(q, trees=48, *, algorithm=None, version=None):
    frame, days = features(q)
    v, t = days[int(len(days) * 0.70)], days[int(len(days) * 0.85)]
    train = frame[(frame.target_end < v) & frame.actual.notna()]
    validation = frame[(frame.day >= v) & (frame.target_end < t) & frame.actual.notna()]
    test = frame[frame.day >= t]
    if min(len(train), len(validation), test.actual.notna().sum()) < 10:
        raise ValueError("可用训练或评估样本不足")
    validation = validation[FEATURES + ["code", "day", "target_end", "actual"]]
    final = pd.concat(
        [validation.assign(split="validation"), test.assign(split="test")],
        ignore_index=True,
    )
    details = {
        "train_start": train.day.min(),
        "train_end": train.day.max(),
        "last_target": train.target_end.max(),
        "validation_start": v,
        "validation_end": validation.day.max(),
        "validation_target": validation.target_end.max(),
        "test_start": t,
        "test_end": days[-1],
        "train_rows": len(train),
        "features": FEATURES,
        "seed": 42,
        "trees": trees,
    }
    models = [
        None,
        make_pipeline(StandardScaler(), Ridge(alpha=5)),
        RandomForestRegressor(
            n_estimators=trees,
            max_depth=8,
            min_samples_leaf=25,
            random_state=42,
            n_jobs=2,
        ),
        GradientBoostingRegressor(
            n_estimators=trees,
            max_depth=3,
            min_samples_leaf=25,
            learning_rate=0.06,
            random_state=42,
        ),
    ]
    candidates = dict(zip(METHODS, models))
    if algorithm:
        candidates["极端随机树"] = ExtraTreesRegressor(
            n_estimators=trees,max_depth=8,min_samples_leaf=25,random_state=42,n_jobs=2)
        candidates = {version: candidates[algorithm]}
        details.update(algorithm=algorithm, version=version)
    scores = {}
    forecasts = []
    for name, model in candidates.items():
        if model is None:
            values = final.vol5.to_numpy()
        else:
            model.fit(train[FEATURES], train.actual)
            values = model.predict(final[FEATURES]).clip(min=0)
        results = final.assign(prediction=values, model=name)
        tested = results[results.split == "test"]
        observed = tested.dropna(subset=["actual"])
        detail = {code: score(part) for code, part in observed.groupby("code")}
        scores[name] = {
            "validation": score(results[results.split == "validation"]),
            "test": score(observed),
            "macro_mae": float(np.mean([s["mae"] for s in detail.values()])),
            "macro_rmse": float(np.mean([s["rmse"] for s in detail.values()])),
            "by_code": detail,
            "importance": extract_importance(model),
        }
        forecasts.append(
            tested[["model", "code", "day", "actual", "prediction", "target_end"]]
        )
    details["selected"] = version or min(METHODS[1:], key=lambda m: scores[m]["validation"]["mae"])
    return details, scores, pd.concat(forecasts, ignore_index=True)
