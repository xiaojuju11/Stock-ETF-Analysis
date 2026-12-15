"""SQLite repositories. A completed run is published atomically."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .source import STORE, now

DDL = """
CREATE TABLE IF NOT EXISTS jobs(
 id INTEGER PRIMARY KEY, mode TEXT, started TEXT, finished TEXT, status TEXT,
 message TEXT, requested_end TEXT, run INTEGER);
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


@contextmanager
def connect():
    path = Path(os.environ.get("ETF_DB", STORE / "market.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    with connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(DDL)


def query(sql, *params):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, params)]


def execute(sql, *params):
    with connect() as con:
        return con.execute(sql, params).lastrowid


def save_frame(con, table, run, frame):
    cols = ",".join(frame.columns)
    args = ",".join("?" for _ in frame.columns)
    con.executemany(
        f"INSERT INTO {table}(run,{cols}) VALUES(?,{args})",
        ((run, *row) for row in frame.itertuples(index=False, name=None)),
    )
