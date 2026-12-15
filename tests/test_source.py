import pandas as pd

from app import db, source
from app.replay import replay


def test_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "test.db"))
    db.init()
    data = replay(50)
    assert len(data) == 1050 and data.code.nunique() == 21

    def reader(code, kind, end):
        return data[data.code == code]

    first = source.collect("20260101", directory=tmp_path, reader=reader)
    second = source.collect("20260101", directory=tmp_path, reader=None)
    assert len(first) == len(second) and second.code.nunique() == 21
    assert "000858" in second.code.values
    with db.connect() as c:
        db.save_frame(c, "raw_quotes", 1, first)
        assert pd.read_sql("select * from raw_quotes", c).shape == (1050, 8)
