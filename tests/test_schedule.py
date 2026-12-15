import threading
from datetime import datetime

from app import db, pipeline, source


def test_close_and_single_launch(monkeypatch, tmp_path):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "jobs.db"))
    monkeypatch.setenv("ETF_MODE", "market")
    monkeypatch.setattr(
        source, "now", lambda: datetime(2026, 12, 15, 17, 59, tzinfo=source.ZONE)
    )
    assert source.last_close() == "20261214"
    monkeypatch.setattr(
        source, "now", lambda: datetime(2026, 12, 15, 18, 0, tzinfo=source.ZONE)
    )
    assert source.last_close() == "20261215"
    db.init()
    calls = []
    stop = threading.Event()

    def once(mode):
        calls.append(mode)
        stop.set()

    monkeypatch.setattr(pipeline, "launch", once)
    pipeline.schedule(stop)
    assert calls == ["market"]
    db.execute(
        "INSERT INTO jobs(mode,status,requested_end) VALUES('market','完成','20261215')"
    )
    stop.clear()
    monkeypatch.setattr(stop, "wait", lambda _: stop.set())
    pipeline.schedule(stop)
    assert calls == ["market"]


def test_fetch_fallback(monkeypatch):
    import requests

    def read(code, kind, end, via_ak):
        if not via_ak:
            raise requests.Timeout()
        return "ok"

    monkeypatch.setattr(source, "read_pair", read)
    assert source.fetch("512800", "ETF", "20261215") == "ok"
