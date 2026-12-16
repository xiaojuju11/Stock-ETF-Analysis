import pandas as pd
import pytest

from app.analysis import aggregate, backtest, compare, prepare
from app.replay import replay


def test_clean_and_join():
    raw = replay(50)
    dirty = pd.concat(
        [
            raw,
            raw.iloc[[0]],
            raw.iloc[[1]].assign(price=1),
            raw.iloc[[2]].assign(code="bad"),
        ]
    )
    q, c = prepare(dirty)
    assert (c["duplicates"], c["unknown"], c["conflict"], c["clean"]) == (
        1,
        1,
        2,
        len(raw) - 1,
    )
    assert not q.duplicated(["code", "day"]).any()
    assert q[q.code == "512800"].iloc[1].flag == "前序缺口"
    assert len(aggregate(q)) == 42


def test_drawdown_and_gap():
    raw = replay(3)
    raw.loc[raw.code == "512800", "adj"] = [100, 120, 90]
    m = compare(prepare(raw)[0], ["512800"])["metrics"][0]
    assert m["gain"] == pytest.approx(-10) and m["draw"] == pytest.approx(25)
    assert (
        compare(prepare(raw.drop(index=1))[0], ["512800"])["metrics"][0]["draw"] is None
    )


def test_basket():
    q, _ = prepare(replay(90))
    r = backtest(q, ["600036", "601398", "601939"], "512800")
    assert len(r["basket"]) == 90 and r["basket"][0] == 100
    s = r["summary"]
    assert s["days"] == 90
    assert s["excess"] == pytest.approx(s["basket_gain"] - s["etf_gain"])
    assert s["basket_vol"] > 0 and s["etf_vol"] > 0
    assert s["basket_draw"] >= 0 and s["etf_draw"] >= 0
    assert s["basket_ratio"] is not None and s["etf_ratio"] is not None


def test_continuous_vol30_ma_and_mom_yoy():
    q, _ = prepare(replay(320))
    codes = ["512800", "600036", "601398", "601939"]
    days = sorted(q.day.unique())
    window = q[q.day >= days[-40]]
    res = compare(window, codes, history=q)
    assert res["vol"]["512800"][0] is not None and res["vol"]["512800"][0] > 0
    assert len(res["ma"]["ma7"]) == len(res["days"])
    assert len(res["ma"]["ma30"]) == len(res["days"])
    assert res["ma"]["ma7"][0] is not None and res["ma"]["ma30"][0] is not None
    assert all(m["mom"] is not None and m["yoy"] is not None for m in res["metrics"])


def test_benchmark_missing_first_day(tmp_path, monkeypatch):
    from app import db, pipeline, views

    monkeypatch.setenv("ETF_DB", str(tmp_path / "bench.db"))
    db.init()
    raw = replay(150)
    first_day = raw.day.min()
    raw = raw[~((raw.code == "000300") & (raw.day == first_day))]
    run = pipeline.publish(raw, "demo", trees=4)
    v = views.view("银行", first_day, raw.day.max(), run)
    bench = v["comparison"]["benchmark"]
    assert bench[0] is None
    assert bench[1] == pytest.approx(100.0)
    assert bench[-1] is not None
