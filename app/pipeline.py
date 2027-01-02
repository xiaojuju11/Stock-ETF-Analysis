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
from .universe import GROUPS, META, build_meta

lock = threading.Lock()


def encode(data):
    return json.dumps(data, ensure_ascii=False, allow_nan=False)


def cleaning_logs(quality):
    """Build human-readable cleaning & missing-value audit lines for console and events."""
    missing_items = sorted(
        (code, int(info.get("missing", 0)))
        for code, info in (quality.get("by_code") or {}).items()
        if int(info.get("missing", 0)) > 0
    )
    missing_detail = (
        "，".join(f"{code} 缺 {count} 天" for code, count in missing_items)
        if missing_items
        else "无缺失"
    )
    line_clean = (
        f"[清洗统计] 检测总数 {quality['input']} 条 | "
        f"去重删除 {quality['duplicates']} 条 | "
        f"冲突隔离 {quality['conflict']} 条 | "
        f"无效删除 {quality['invalid']} 条 | "
        f"未知代码 {quality['unknown']} 条 | "
        f"保留 {quality['clean']} 条"
    )
    line_missing = (
        f"[缺失处理] 透视矩阵缺失 {quality['missing']} 个（{missing_detail}），"
        "按“不填零、不插值、留空并延续滚动窗口、含缺口区间不报最大回撤”处理"
    )
    line_extreme = (
        f"[异常标记] 单日涨跌幅绝对值大于 10% 共 {quality['extreme']} 条，"
        "保留真实行情并标注为“大幅波动”"
    )
    return [line_clean, line_missing, line_extreme]


def active_groups():
    custom = db.get_setting("custom_groups", {})
    merged = dict(GROUPS)
    if isinstance(custom, dict):
        for sector, items in custom.items():
            if sector not in merged and isinstance(items, (list, tuple)) and len(items) == 5:
                merged[sector] = tuple(items)
    return merged


def active_meta():
    return build_meta(active_groups())


def publish(raw, mode, trees=48, log=None, meta=None):
    target_meta = meta if meta is not None else META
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
        (mode + signature + target_meta.to_csv(index=False) + encode(config)).encode()
    ).hexdigest()
    old = db.query("SELECT id,quality FROM runs WHERE fingerprint=?", key)
    if old:
        if log:
            for line in cleaning_logs(json.loads(old[0]["quality"])):
                log(line)
        return old[0]["id"]
    clean, quality = prepare(raw, meta=target_meta)
    if log:
        for line in cleaning_logs(quality):
            log(line)
    if set(clean.code) != set(target_meta.code):
        raise ValueError("样本不全，暂不发布")
    measures = aggregate(clean)
    info, scores, forecast = train(clean, trees)
    with db.connect() as con:
        run = con.execute(
            "INSERT INTO runs(created,mode,fingerprint,quality,config,summary) VALUES(?,?,?,?,?,?)",
            (db.stamp(), mode, key, encode(quality), encode(config), encode(info)),
        ).lastrowid
        db.save_frame(con, "instruments", run, target_meta)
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


def register(run, algorithm, trees):
    """Train only the requested estimator on the exact stored snapshot."""
    with db.connect() as con:
        if not con.execute("SELECT 1 FROM runs WHERE id=?",(run,)).fetchone():
            raise ValueError("快照不存在")
        q = pd.read_sql("""SELECT c.day,c.code,c.adj,c.volume,c.ret,i.kind
            FROM clean_quotes c JOIN instruments i USING(run,code)
            WHERE c.run=? ORDER BY c.code,c.day""",con,params=(run,))
        existing = {r[0] for r in con.execute("SELECT model FROM model_runs WHERE run=?",(run,))}
    serial = 2 if algorithm in existing else 1
    while f"{algorithm} v{serial}" in existing:
        serial += 1
    version = f"{algorithm} v{serial}"
    info,scores,pred = train(q, trees,algorithm=algorithm,version=version)
    info.update(created=db.stamp(),sklearn=sklearn.__version__)
    with db.connect() as con:
        con.execute("INSERT INTO model_runs(run,model,settings,scores) VALUES(?,?,?,?)",
                    (run,version,encode(info),encode(scores[version])))
        db.save_frame(con,"forecasts",run,pred.astype(object).where(pred.notna(),None))
    return {"model":version,"test":scores[version]["test"]}


def latest():
    rows = db.query("SELECT run FROM jobs WHERE status='完成' ORDER BY id DESC LIMIT 1")
    return rows[0]["run"] if rows else None


def run_job(job, mode, end, trees):
    def progress(message):
        db.execute("INSERT INTO events VALUES(?,?,?)", job, db.stamp(), message)
        db.execute("UPDATE jobs SET message=? WHERE id=?", message, job)

    def emit_cleaning(message):
        print(message, flush=True)
        progress(message)

    try:
        target_meta = META if mode == "demo" else active_meta()
        raw = (
            source.collect(end, progress, meta=target_meta)
            if mode == "market"
            else replay()
        )
        progress(f"已读入 {len(raw)} 行，正在清洗、评估模型")
        run = publish(raw, mode, trees, log=emit_cleaning, meta=target_meta)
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


def launch(mode="market", background=True, trees=48, end=None):
    if not lock.acquire(blocking=False):
        return None
    end = end or source.last_close()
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


def scheduled_backup():
    now = source.now()
    if now.hour < 20 or not lock.acquire(blocking=False):
        return
    try:
        if not db.query("SELECT 1 FROM runs LIMIT 1"):
            return
        prefix = f"{db.db_path().stem}-{now:%Y%m%d}-"
        if not any(p.name.startswith(prefix) for p in backup.backup_dir().glob("*-scheduled-*.db")):
            meta = backup.create_backup(reason="scheduled")
            from . import auth

            auth.audit("system", "system", "定时备份", meta["name"], detail=f"快照={meta['runs']}")
            return meta
    finally:
        lock.release()


def backup_loop(stop):
    while not stop.wait(60):
        try:
            scheduled_backup()
        except Exception:
            traceback.print_exc()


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
