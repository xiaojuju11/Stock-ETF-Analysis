import json

from app import backup, db, pipeline
from app.replay import replay


def test_publish(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "case.db"))
    db.init()
    raw = replay(140)
    monkeypatch.setattr(pipeline, "replay", lambda: raw)
    pipeline.launch("demo", False, 3)
    run = pipeline.latest()
    assert run and pipeline.publish(raw, "demo", 3) == run
    assert db.query("SELECT count(*) n FROM raw_quotes")[0]["n"] == len(raw)
    assert len(db.query("SELECT * FROM model_runs")) == 4
    cfg = json.loads(db.query("SELECT config FROM runs WHERE id=?", run)[0]["config"])
    assert cfg["schema"] == 2
    backups = backup.list_backups()
    assert len(backups) == 1 and backups[0]["reason"] == "auto"
    monkeypatch.setattr(pipeline.source, "collect", lambda *_: raw.head(5))
    pipeline.launch("market", False, 3)
    assert (
        pipeline.latest() == run
        and db.query("SELECT status FROM jobs ORDER BY id DESC")[0]["status"] == "失败"
    )
