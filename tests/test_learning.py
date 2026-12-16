import pytest

from app.analysis import SCALE, prepare
from app.learning import features, train
from app.replay import replay


def test_purged_splits():
    q, _ = prepare(replay(150))
    details, scores, f = train(q, trees=4)
    assert details["last_target"] < details["validation_start"]
    assert details["validation_target"] < details["test_start"]
    assert list(scores.keys()) == ["历史基线", "岭回归", "随机森林", "梯度提升"]
    assert len(set(m["test"]["n"] for m in scores.values())) == 1
    assert f[f.day == f.day.max()].actual.isna().all()
    for name in ("岭回归", "随机森林", "梯度提升"):
        imp = scores[name]["importance"]
        assert len(imp) == 6
        assert sum(item["weight"] for item in imp) == pytest.approx(100.0, abs=0.2)
        assert imp[0]["weight"] >= imp[-1]["weight"]
    rows, _ = features(q)
    one = rows.iloc[0]
    expected = (
        q[(q.code == one.code) & (q.day > one.day)].ret.head(5).std() * SCALE * 100
    )
    assert one.actual == pytest.approx(expected)
