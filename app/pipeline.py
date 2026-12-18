"""Publish only complete snapshots and retain the last good result on any failure."""

import hashlib
import json
import os
import threading
import traceback
from datetime import timedelta

import numpy as np
import pandas as pd
import sklearn

from . import backup, db, source
from .analysis import aggregate, prepare
from .learning import train
from .replay import replay
from .universe import META

lock = threading.Lock()


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False)


def publish(raw, mode, trees=48):
    signature = (
        raw.drop(columns="fetched")
        .sort_values(["day", "code"])
        .to_csv(index=False, float_format="%.9g")
    )
    config = {
        "schema": 2,
        "seed": 42,
        "trees": trees,
        "pandas": pd.__version__,
        "sklearn": sklearn.__version__,
        "numpy": np.__version__,
    }
    key = hashlib.sha256(
        (mode + signature + META.to_csv(index=False) + encode(config)).encode()
    ).hexdigest()
    old = db.query("SELECT id FROM runs WHERE fingerprint=?", key)
    if old:
        return old[0]["id"]
    clean, quality = prepare(raw)
    if set(clean.code) != set(META.code):
        raise ValueError("样本不全，暂不发布")
    measures = aggregate(clean)
    info, scores, forecast = train(clean, trees)
    with db.connect() as con:
        run = con.execute(
            "INSERT INTO runs(created,mode,fingerprint,quality,config,summary) VALUES(?,?,?,?,?,?)",
            (db.stamp(), mode, key, encode(quality), encode(config), encode(info)),
        ).lastrowid
        db.save_frame(con, "instruments", run, META)
        db.save_frame(con, "raw_quotes", run, raw)
        db.save_frame(
            con,
            "clean_quotes",
            run,
            clean.drop(columns=["name", "kind", "sector", "track", "peer"]),
        )
        db.save_frame(con, "metrics", run, measures)
        db.save_frame(
            con, "forecasts", run, forecast.astype(object).where(forecast.notna(), None)
        )
        for name, value in scores.items():
            con.execute(
                "INSERT INTO model_runs(run,model,settings,scores) VALUES(?,?,?,?)",
                (run, name, encode(info), encode(value)),
            )
    from . import views

    views.clear_cache()
    return run


def latest():
    rows = db.query("SELECT run FROM jobs WHERE status='完成' ORDER BY id DESC LIMIT 1")
    return rows[0]["run"] if rows else None


def run_job(job, mode, end, trees):
    def progress(message):
        db.execute("INSERT INTO events VALUES(?,?,?)", job, db.stamp(), message)
        db.execute("UPDATE jobs SET message=? WHERE id=?", message, job)

    try:
        raw = source.collect(end, progress) if mode == "market" else replay()
        progress(f"已读入 {len(raw)} 行，正在清洗、评估模型")
        run = publish(raw, mode, trees)
        db.execute(
            "UPDATE jobs SET status=?,message=?,finished=?,run=? WHERE id=?",
            "完成",
            f"{len(raw):,} 行，快照 #{run}",
            db.stamp(),
            run,
            job,
        )
        try:
            b = backup.create_backup(reason="auto")
            db.execute(
                "INSERT INTO events VALUES(?,?,?)",
                job,
                db.stamp(),
                f"已自动备份 {b['name']}",
            )
        except Exception as b_exc:  # noqa: BLE001 - auto-backup failure must not fail published snapshot
            db.execute(
                "INSERT INTO events VALUES(?,?,?)",
                job,
                db.stamp(),
                f"自动备份跳过：{type(b_exc).__name__} {b_exc}"[:200],
            )
    except Exception as exc:  # noqa: BLE001 - record any job error into jobs table before releasing lock
        traceback.print_exc()
        db.execute(
            "UPDATE jobs SET status=?,message=?,finished=? WHERE id=?",
            "失败",
            f"{type(exc).__name__} {exc}"[:400],
            db.stamp(),
            job,
        )
    finally:
        lock.release()


def launch(mode="market", background=True, trees=48):
    if not lock.acquire(blocking=False):
        return None
    end = source.last_close()
    try:
        job = db.execute(
            "INSERT INTO jobs(mode,started,status,message,requested_end) VALUES(?,?,?,?,?)",
            mode,
            db.stamp(),
            "运行中",
            "正在读取数据",
            end,
        )
    except Exception:
        lock.release()
        raise
    args = (job, mode, end, trees)
    if background:
        threading.Thread(target=run_job, args=args, daemon=True).start()
    else:
        run_job(*args)
    return job


def schedule(stop):
    mode = os.getenv("ETF_MODE", "market")
    if mode == "manual":
        return
    while not stop.is_set():
        end = source.last_close()
        if not db.query(
            "SELECT id FROM jobs WHERE mode=? AND requested_end=? AND status IN (?,?)",
            mode,
            end,
            "完成",
            "失败",
        ):
            launch(mode)
        stop.wait(30)


def next_run():
    n = source.now()
    return (
        n.replace(hour=18, minute=0, second=0, microsecond=0)
        + timedelta(days=int(n.hour >= 18))
    ).isoformat()


if __name__ == "__main__":
    import sys

    db.init()
    job = launch("demo" if "--demo" in sys.argv else "market", False)
    result = db.query("SELECT * FROM jobs WHERE id=?", job)[0]
    print(result)
    if not result["run"]:
        raise SystemExit(1)
