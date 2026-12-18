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


def test_gap_consistency_for_ma_vol30_backtest_and_aggregate():
    raw = replay(80)
    days = sorted(raw.day.unique())
    gap_day = days[40]
    # Remove one trading day from ETF 512800 (gap) and another from stock 600036
    gapped = raw[~((raw.code == "512800") & (raw.day == gap_day))]
    gapped = gapped[~((gapped.code == "600036") & (gapped.day == days[35]))]
    q, _ = prepare(gapped)
    codes = ["512800", "600036", "601398", "601939"]

    res_pre = compare(q, codes, history=q)
    # ETF MA7 must be None on gap_day and the next 6 sessions (incomplete rolling window)
    gap_idx = res_pre["days"].index(gap_day)
    assert res_pre["ma"]["ma7"][gap_idx] is None
    assert res_pre["ma"]["ma7"][gap_idx + 1] is None

    # Fallback vol30 path (without vol30 column) must match per-code gap semantics:
    # stock 600036's gap at days[35] must NOT blank out unaffected 601398's vol30.
    q_no_vol = q.drop(columns=["vol30"])
    res_fallback = compare(q_no_vol, codes, history=q_no_vol)
    assert res_fallback["vol"]["601398"][gap_idx] is not None
    assert res_fallback["vol"]["601398"][gap_idx] == pytest.approx(
        res_pre["vol"]["601398"][gap_idx]
    )

    # backtest handles completely missing constituent cleanly without KeyError
    missing_member = q[q.code != "601939"]
    assert backtest(missing_member, ["600036", "601398", "601939"], "512800") == {}

    # aggregate is invariant to input row shuffling and handles empty frame
    agg_sorted = aggregate(q)
    agg_shuffled = aggregate(q.sample(frac=1, random_state=7))
    pd.testing.assert_frame_equal(
        agg_sorted.sort_values(["year", "code"]).reset_index(drop=True),
        agg_shuffled.sort_values(["year", "code"]).reset_index(drop=True),
    )
    assert aggregate(q.iloc[0:0]).empty


def test_market_cache_lru_eviction(tmp_path, monkeypatch):
    from app import views

    views.clear_cache()
    monkeypatch.setattr(views, "_MAX_CACHE", 2)
    monkeypatch.setattr(views.db, "db_path", lambda: tmp_path / "lru.db")
    monkeypatch.setattr(
        views.pd, "read_sql", lambda sql, con, params: pd.DataFrame(columns=["day", "code", "adj", "sector", "kind"])
    )
    monkeypatch.setattr(views, "seasonal", lambda frame: [])
    views._market_bundle(None, 1)
    views._market_bundle(None, 2)
    # Touch run 1 so run 2 becomes LRU
    views._market_bundle(None, 1)
    views._market_bundle(None, 3)
    keys = [run_id for _, run_id in views._MARKET_CACHE]
    assert keys == [1, 3]
    views.clear_cache()


def test_sector_wide_gap_breaks_moving_averages():
    raw = replay(90)
    codes = ["512800", "600036", "601398", "601939"]
    dates = sorted(raw.day.unique())
    q, _ = prepare(raw[~((raw.day == dates[40]) & raw.code.isin(codes))])
    sector = q[q.code.isin(codes)]
    result = compare(sector[sector.day >= dates[30]], codes, history=sector, sessions=dates)
    i = result["days"].index(dates[40])
    for n in (7, 30):
        series = result["ma"][f"ma{n}"]
        assert series[i:i+n] == [None] * n
        assert series[i+n] is not None


def test_backtest_does_not_annualize_gap_as_one_day():
    raw = replay(10)
    codes = ["512800", "600036", "601398", "601939"]
    dates = sorted(raw.day.unique())
    q, _ = prepare(raw[~((raw.day == dates[2]) & (raw.code == codes[1]))])
    short = backtest(q[q.day <= dates[3]], codes[1:], codes[0])["summary"]
    assert short["basket_vol"] is None and short["etf_vol"] is None
    assert short["basket_ratio"] is None and short["etf_ratio"] is None
    result = backtest(q, codes[1:], codes[0])["summary"]
    assert result["etf_vol"] == pytest.approx(compare(q, codes)["metrics"][0]["vol"])
    ann = ((1 + result["etf_gain"] / 100) ** (252 / 9) - 1) * 100
    assert result["etf_ratio"] == pytest.approx(ann / result["etf_vol"])
