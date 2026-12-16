import pytest

from app import backup, db, pipeline
from app.replay import replay


def test_settings_roundtrip_and_indexes(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "app.db"))
    db.init()
    assert db.get_setting("watch", []) == []
    db.set_setting("watch", ["512800", "600036"])
    db.set_setting("threshold", 24)
    assert db.get_setting("watch", []) == ["512800", "600036"]
    assert db.get_setting("threshold", 30) == 24
    indexes = {
        r["name"]
        for r in db.query("SELECT name FROM sqlite_master WHERE type='index'")
    }
    assert "clean_day" in indexes and "clean_code" in indexes


def test_backup_restore_consistency_and_safety(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "market.db"))
    db.init()
    raw = replay(60)
    db.execute("INSERT INTO runs(created,mode,fingerprint,quality,config,summary) VALUES('2026-01-01','demo','fp1','{}','{}','{}')")
    with db.connect() as con:
        db.save_frame(con, "raw_quotes", 1, raw)

    meta = backup.create_backup(reason="manual", keep=2)
    assert meta["integrity"] == "ok"
    assert meta["runs"] == 1
    assert meta["raw_quotes"] == len(raw)
    assert len(backup.list_backups()) == 1

    # Mutate database after backup
    db.execute("DELETE FROM raw_quotes")
    assert db.query("SELECT count(*) n FROM raw_quotes")[0]["n"] == 0

    called = []
    restored = backup.restore_backup(meta["name"], on_restored=lambda: called.append(1))
    assert restored["integrity"] == "ok"
    assert restored["raw_quotes"] == len(raw)
    assert db.query("SELECT count(*) n FROM raw_quotes")[0]["n"] == len(raw)
    assert called == [1]

    # Retention keeps at most `keep` backups (excluding none; total <= keep when enforced)
    backup.create_backup(reason="auto", keep=2)
    backup.create_backup(reason="auto", keep=2)
    assert len(backup.list_backups()) <= 2

    # Reject path traversal
    with pytest.raises(ValueError):
        backup.restore_backup("../market.db")
    with pytest.raises(ValueError):
        backup.restore_backup("sub/bad.db")
    with pytest.raises(FileNotFoundError):
        backup.restore_backup("nonexistent.db")


def test_dictionary_structure():
    info = backup.dictionary()
    assert len(info["tables"]) == 10
    assert len(info["indicators"]) >= 5
