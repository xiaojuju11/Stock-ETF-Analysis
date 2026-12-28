"""SQLite repositories. A completed run is published atomically."""

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .source import STORE, now
from .security import cipher, seal, unseal

DDL = """
CREATE TABLE IF NOT EXISTS jobs(
 id INTEGER PRIMARY KEY, mode TEXT, started TEXT, finished TEXT, status TEXT,
 message TEXT, requested_end TEXT, run INTEGER);
CREATE INDEX IF NOT EXISTS jobs_mode_end ON jobs(mode,requested_end,status);
CREATE INDEX IF NOT EXISTS jobs_status_id ON jobs(status,id);
CREATE TABLE IF NOT EXISTS events(job INTEGER, at TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS runs(
 id INTEGER PRIMARY KEY, created TEXT, mode TEXT, fingerprint TEXT UNIQUE,
 quality TEXT, config TEXT, summary TEXT);
CREATE TABLE IF NOT EXISTS instruments(
 run INTEGER, code TEXT, name TEXT, sector TEXT, kind TEXT, track TEXT, peer TEXT,
 PRIMARY KEY(run,code));
CREATE TABLE IF NOT EXISTS raw_quotes(
 run INTEGER, code TEXT, day TEXT, price REAL, volume REAL, adj REAL, source TEXT, fetched TEXT);
CREATE INDEX IF NOT EXISTS raw_key ON raw_quotes(run,code,day);
CREATE TABLE IF NOT EXISTS clean_quotes(
 run INTEGER, code TEXT, day TEXT, price REAL, volume REAL, adj REAL,
 source TEXT, fetched TEXT, flag TEXT, ret REAL, vol7 REAL, vol30 REAL,
 PRIMARY KEY(run,code,day));
CREATE INDEX IF NOT EXISTS clean_day ON clean_quotes(run,day);
CREATE INDEX IF NOT EXISTS clean_code ON clean_quotes(run,code);
CREATE TABLE IF NOT EXISTS metrics(
 run INTEGER, sector TEXT, kind TEXT, code TEXT, year TEXT, n INTEGER,
 gain REAL, vol REAL, draw REAL, PRIMARY KEY(run,code,year));
CREATE TABLE IF NOT EXISTS model_runs(
 run INTEGER, model TEXT, settings TEXT, scores TEXT, enabled INTEGER DEFAULT 1,
 PRIMARY KEY(run,model));
CREATE TABLE IF NOT EXISTS forecasts(
 run INTEGER, model TEXT, code TEXT, day TEXT, actual REAL, prediction REAL, target_end TEXT,
 PRIMARY KEY(run,model,code,day));
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
"""


def stamp():
    return now().isoformat(timespec="seconds")


def db_path():
    return Path(os.environ.get("ETF_DB", STORE / "market.db")).resolve()


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


MIGRATIONS = {
    "jobs": [
        ("requested_end", "TEXT"),
        ("run", "INTEGER"),
    ],
    "clean_quotes": [
        ("flag", "TEXT"),
        ("ret", "REAL"),
        ("vol7", "REAL"),
        ("vol30", "REAL"),
    ],
    "model_runs": [
        ("enabled", "INTEGER DEFAULT 1"),
    ],
    "forecasts": [
        ("target_end", "TEXT"),
    ],
}


def _migrate(con):
    for table, columns in MIGRATIONS.items():
        existing = {
            row[1] for row in con.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if not existing:
            continue
        for col, definition in columns:
            if col not in existing:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {definition}")


def init():
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        _migrate(con)
        con.executescript(DDL)
        rows = con.execute("SELECT key,value FROM settings").fetchall()
        box = cipher(db_path(), create=not any(r["value"].startswith("enc:") for r in rows))
        for key, value in rows:
            if value.startswith("enc:"):
                unseal(box, key, value)
            else:
                con.execute("UPDATE settings SET value=? WHERE key=?",
                            (seal(box, key, json.loads(value)), key))


def query(sql, *params):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, params)]


def execute(sql, *params):
    with connect() as con:
        return con.execute(sql, params).lastrowid


def get_setting(key, default=None):
    rows = query("SELECT value FROM settings WHERE key=?", key)
    if not rows:
        return default
    return unseal(cipher(db_path()), key, rows[0]["value"])


def set_setting(key, value):
    set_settings({key: value})


def set_settings(values):
    box = cipher(db_path())
    with connect() as con:
        con.executemany(
            "INSERT INTO settings(key,value) VALUES(?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            [(key, seal(box, key, value)) for key, value in values.items()],
        )


def save_frame(con, table, run, frame):
    cols = ",".join(frame.columns)
    args = ",".join("?" for _ in frame.columns)
    con.executemany(
        f"INSERT INTO {table}(run,{cols}) VALUES(?,{args})",
        ((run, *row) for row in frame.itertuples(index=False, name=None)),
    )
