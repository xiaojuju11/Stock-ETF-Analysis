import sqlite3

import pytest

from app import backup, db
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
    assert {
        "clean_day",
        "clean_code",
        "jobs_mode_end",
        "jobs_status_id",
    }.issubset(indexes)


def test_legacy_table_column_migration(tmp_path, monkeypatch):
    db_file = tmp_path / "legacy.db"
    monkeypatch.setenv("ETF_DB", str(db_file))
    con = sqlite3.connect(db_file)
    try:
        con.executescript(
            """
            CREATE TABLE jobs(id INTEGER PRIMARY KEY, mode TEXT, started TEXT, finished TEXT, status TEXT, message TEXT);
            CREATE TABLE clean_quotes(run INTEGER, code TEXT, day TEXT, price REAL, volume REAL, adj REAL, source TEXT, fetched TEXT, PRIMARY KEY(run,code,day));
            CREATE TABLE model_runs(run INTEGER, model TEXT, settings TEXT, scores TEXT, PRIMARY KEY(run,model));
            CREATE TABLE forecasts(run INTEGER, model TEXT, code TEXT, day TEXT, actual REAL, prediction REAL, PRIMARY KEY(run,model,code,day));
            INSERT INTO model_runs(run,model,settings,scores) VALUES(1,'岭回归','{}','{}');
            """
        )
        con.commit()
    finally:
        con.close()

    db.init()
    with db.connect() as con:
        cq_cols = {r[1] for r in con.execute("PRAGMA table_info(clean_quotes)")}
        mr_cols = {r[1] for r in con.execute("PRAGMA table_info(model_runs)")}
        fc_cols = {r[1] for r in con.execute("PRAGMA table_info(forecasts)")}
        jb_cols = {r[1] for r in con.execute("PRAGMA table_info(jobs)")}
        enabled_val = con.execute(
            "SELECT enabled FROM model_runs WHERE run=1 AND model='岭回归'"
        ).fetchone()[0]
    assert {"flag", "ret", "vol7", "vol30"}.issubset(cq_cols)
    assert "enabled" in mr_cols and enabled_val == 1
    assert "target_end" in fc_cols
    assert {"requested_end", "run"}.issubset(jb_cols)


def test_backup_restore_consistency_and_safety(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "market.db"))
    db.init()
    raw = replay(60)
    db.execute(
        "INSERT INTO runs(created,mode,fingerprint,quality,config,summary) VALUES('2026-01-01','demo','fp1','{}','{}','{}')"
    )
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

    # Retention keeps at most `keep` backups and prioritizes keeping manual backups
    backup.create_backup(reason="auto", keep=2)
    backup.create_backup(reason="auto", keep=2)
    remaining = backup.list_backups()
    assert len(remaining) <= 2
    assert any(b["name"] == meta["name"] for b in remaining)

    # Reject path traversal and leading-dot names
    for bad in ("../market.db", "sub/bad.db", ".hidden.db", "..db"):
        with pytest.raises(ValueError):
            backup.restore_backup(bad)
    with pytest.raises(FileNotFoundError):
        backup.restore_backup("nonexistent.db")

    # Corrupted .db file rejected as ValueError without harming target DB
    corrupt = backup.backup_dir() / "corrupt.db"
    corrupt.write_bytes(b"not a valid sqlite database file")
    with pytest.raises(ValueError):
        backup.restore_backup("corrupt.db")
    assert db.query("SELECT count(*) n FROM raw_quotes")[0]["n"] == len(raw)


def test_restore_auto_rollback_on_post_check_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "rollback.db"))
    db.init()
    db.set_setting("threshold", 25)
    b1 = backup.create_backup(reason="manual", keep=10)
    db.set_setting("threshold", 42)

    real_inspect = backup._inspect
    calls = {"n": 0}

    def flaky_inspect(path):
        calls["n"] += 1
        res = real_inspect(path)
        # Fail the post-restore inspection (3rd call: 1=source, 2=pre-restore part, 3=post target)
        if calls["n"] == 3:
            return "corrupted", res[1]
        return res

    monkeypatch.setattr(backup, "_inspect", flaky_inspect)
    with pytest.raises(RuntimeError, match="已回滚"):
        backup.restore_backup(b1["name"])
    # Active database must be rolled back to the pre-restore state (threshold=42)
    assert db.get_setting("threshold") == 42


@pytest.mark.parametrize("case", ["empty", "other", "missing_column", "future"])
def test_reject_incompatible_backup_before_overwrite(tmp_path, monkeypatch, case):
    monkeypatch.setenv("ETF_DB", str(tmp_path / "market.db"))
    db.init()
    db.set_setting("threshold", 42)
    path = backup.backup_dir() / "invalid.db"
    path.touch()
    con = sqlite3.connect(path)
    try:
        if case == "other":
            con.execute("CREATE TABLE other(id INTEGER)")
        if case in ("missing_column", "future"):
            con.executescript(db.DDL)
            if case == "future":
                con.execute("PRAGMA user_version=999")
            else:
                con.execute("ALTER TABLE runs RENAME COLUMN quality TO unknown")
    finally:
        con.close()
    with pytest.raises(ValueError):
        backup.restore_backup(path.name)
    assert db.get_setting("threshold") == 42
    assert list(backup.backup_dir().glob("*.db")) == [path]


def test_dictionary_structure():
    info = backup.dictionary()
    assert len(info["tables"]) == 10
    assert len(info["indicators"]) >= 5
