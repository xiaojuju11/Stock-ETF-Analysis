from app.analysis import prepare
from app.context import cross_section, seasonal
from app.replay import replay


def test_common_dates_and_month_boundaries():
    q, _ = prepare(replay(500))
    q = q[q.kind != "指数"]
    rows = cross_section(q, q.day.min(), q.day.max())
    assert len(rows["rows"]) == 5 and rows["observations"] == 499
    assert rows["rows"][0]["delta"] >= rows["rows"][-1]["delta"]
    assert all(sum(r["counts"]) == q.day.str[:7].nunique() - 2 for r in seasonal(q))
    assert cross_section(q, q.day.min(), q.day.min()) is None
