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


def test_manual_collect_requests_today(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app

    monkeypatch.setenv("ETF_DB", str(tmp_path / "manual.db"))
    monkeypatch.setenv("ETF_MODE", "manual")
    monkeypatch.setattr(
        source, "now", lambda: datetime(2026, 12, 28, 15, 10, tzinfo=source.ZONE)
    )
    assert source.last_close() == "20261227"
    seen = {}

    def fake_launch(mode, trees=48, end=None):
        seen.update(mode=mode, trees=trees, end=end)
        return 7

    monkeypatch.setattr(pipeline, "launch", fake_launch)
    with TestClient(app, base_url="https://127.0.0.1") as c:
        assert c.post(
            "/api/setup", json={"username": "admin1", "password": "strong-password-1"}
        ).is_success
        res = c.post("/api/collect/market")
        assert res.status_code == 200
        assert res.json() == {"job": 7, "requested_end": "20261228"}
        assert seen == {"mode": "market", "trees": 48, "end": "20261228"}
        res_demo = c.post("/api/collect/demo")
        assert res_demo.status_code == 200
        assert res_demo.json() == {"job": 7, "requested_end": "20261227"}
        assert seen == {"mode": "demo", "trees": 48, "end": None}


def test_scheduled_backup_skips_empty_db(monkeypatch, tmp_path):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "empty.db"))
    monkeypatch.setattr(
        source, "now", lambda: datetime(2026, 12, 28, 21, 5, tzinfo=source.ZONE)
    )
    db.init()
    assert pipeline.scheduled_backup() is None
    assert not list((tmp_path / "backups").glob("*.db"))
