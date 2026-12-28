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
    events = [r["message"] for r in db.query("SELECT message FROM events")]
    assert any(m.startswith("[清洗统计]") and f"检测总数 {len(raw)} 条" in m for m in events)
    assert any(m.startswith("[缺失处理]") and "不填零" in m for m in events)
    assert any(m.startswith("[异常标记]") and "大幅波动" in m for m in events)
    sample_lines = pipeline.cleaning_logs(
        {
            "input": 25164,
            "duplicates": 1,
            "conflict": 2,
            "invalid": 3,
            "unknown": 0,
            "clean": 25158,
            "missing": 15,
            "extreme": 51,
            "by_code": {"688012": {"missing": 9}, "688981": {"missing": 6}},
        }
    )
    assert "去重删除 1 条" in sample_lines[0]
    assert "688012 缺 9 天" in sample_lines[1] and "688981 缺 6 天" in sample_lines[1]
    assert "51 条" in sample_lines[2]
    monkeypatch.setattr(pipeline.source, "collect", lambda *_: raw.head(5))
    pipeline.launch("market", False, 3)
    assert (
        pipeline.latest() == run
        and db.query("SELECT status FROM jobs ORDER BY id DESC")[0]["status"] == "失败"
    )
