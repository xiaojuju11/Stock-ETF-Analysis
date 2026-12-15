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
