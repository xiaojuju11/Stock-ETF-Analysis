import pytest

from app.analysis import SCALE, prepare
from app.learning import features, train
from app.replay import replay


def test_purged_splits():
    q, _ = prepare(replay(150))
    details, scores, f = train(q, trees=4)
    assert details["last_target"] < details["validation_start"]
    assert details["validation_target"] < details["test_start"]
    assert len(set(m["test"]["n"] for m in scores.values())) == 1
    assert f[f.day == f.day.max()].actual.isna().all()
    rows, _ = features(q)
    one = rows.iloc[0]
    expected = (
        q[(q.code == one.code) & (q.day > one.day)].ret.head(5).std() * SCALE * 100
    )
    assert one.actual == pytest.approx(expected)
