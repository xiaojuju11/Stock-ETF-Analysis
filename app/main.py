"""Local single-worker service. Run with python -m uvicorn app.main:app."""

import os
import threading
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal

import plotly
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import backup, db, pipeline
from .exports import csv_bytes, report, workbook
from .source import ROOT
from .universe import GROUPS, META
from .views import clear_cache, snapshot, view


@asynccontextmanager
async def lifespan(app):
    db.init()
    db.execute(
        "UPDATE jobs SET status='中断',finished=? WHERE status='运行中'", db.stamp()
    )
    stop = threading.Event()
    thread = threading.Thread(target=pipeline.schedule, args=(stop,), daemon=True)
    thread.start()
    yield
    stop.set()
    thread.join(timeout=2)


app = FastAPI(title="同行研析", lifespan=lifespan)


@app.get("/api/state")
def state():
    jobs = db.query("SELECT * FROM jobs ORDER BY id DESC LIMIT 12")
    runs = db.query("SELECT id,created,mode FROM runs ORDER BY id DESC")
    events = db.query("SELECT * FROM events ORDER BY rowid DESC LIMIT 24")
    latest = pipeline.latest()
    mode = os.getenv("ETF_MODE", "market")
    return dict(
        sectors=list(GROUPS),
        names=dict(zip(META.code, META.name)),
        runs=runs,
        current=snapshot(latest) if latest else None,
        jobs=jobs,
        events=events,
        schedule=mode,
        next=None if mode == "manual" else pipeline.next_run(),
    )


@app.post("/api/collect/{mode}")
def collect(mode: Literal["market", "demo"], trees: Literal["48", "80"] = "48"):
    job = pipeline.launch(mode, trees=int(trees))
    if job is None:
        raise HTTPException(409, "已有采集任务运行中")
    return {"job": job}


class Toggle(BaseModel):
    enabled: bool


class SettingsBody(BaseModel):
    watch: list[str] = Field(default_factory=list)
    threshold: float = Field(default=30, ge=1, le=300)


@app.get("/api/settings")
def get_settings():
    return {
        "watch": db.get_setting("watch", []),
        "threshold": db.get_setting("threshold", 30),
    }


@app.put("/api/settings")
def put_settings(body: SettingsBody):
    cleaned = list(dict.fromkeys(str(c).strip() for c in body.watch if str(c).strip()))
    db.set_setting("watch", cleaned)
    db.set_setting("threshold", body.threshold)
    return {"watch": cleaned, "threshold": body.threshold}


@app.get("/api/backups")
def backups_list():
    return backup.list_backups()


@app.post("/api/backups")
def backups_create():
    if not pipeline.lock.acquire(blocking=False):
        raise HTTPException(409, "采集任务运行中，请稍后再备份")
    try:
        return backup.create_backup(reason="manual")
    finally:
        pipeline.lock.release()


@app.post("/api/backups/{name}/restore")
def backups_restore(name: str):
    if not pipeline.lock.acquire(blocking=False):
        raise HTTPException(409, "采集任务运行中，请稍后再恢复备份")
    try:
        return backup.restore_backup(name, on_restored=clear_cache)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    finally:
        pipeline.lock.release()


@app.get("/api/dictionary")
def get_dictionary():
    return backup.dictionary()


@app.put("/api/models/{run}/{model}")
def toggle(run: int, model: str, body: Toggle):
    with db.connect() as con:
        if (
            model == "历史基线"
            or not con.execute(
                "SELECT 1 FROM model_runs WHERE run=? AND model=?", (run, model)
            ).fetchone()
        ):
            raise HTTPException(400, "仅可操作已注册的回归模型")
        if (
            not body.enabled
            and not con.execute(
                "SELECT 1 FROM model_runs WHERE run=? AND enabled=1 AND model NOT IN (?,?)",
                (run, model, "历史基线"),
            ).fetchone()
        ):
            raise HTTPException(409, "至少保留一个启用的回归模型")
        con.execute(
            "UPDATE model_runs SET enabled=? WHERE run=? AND model=?",
            (int(body.enabled), run, model),
        )
    return body


@app.get("/api/view")
def dashboard(
    sector: str = "银行",
    start: date | None = None,
    end: date | None = None,
    run: int = 0,
    code: str = "",
    kind: str = "",
    export: Literal["", "csv", "xlsx", "docx"] = "",
):
    try:
        v = view(sector, str(start or ""), str(end or ""), run, code, kind)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not export:
        return v
    if export in ("xlsx", "csv") and not v["records"]:
        raise HTTPException(422, "明细筛选没有匹配记录")
    filename = f"research-{v['info']['id']}-{v['meta'][0]['code']}.{export}"
    if export == "csv":
        return Response(
            csv_bytes(v),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    fn, typ = (
        (workbook, "spreadsheetml.sheet")
        if export == "xlsx"
        else (report, "wordprocessingml.document")
    )
    return Response(
        fn(v),
        media_type="application/vnd.openxmlformats-officedocument." + typ,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/plotly.js")
def plotly_js():
    return FileResponse(
        Path(plotly.__file__).parent / "package_data/plotly.min.js",
        media_type="text/javascript",
    )


app.mount(
    "/",
    StaticFiles(directory=ROOT / "frontend", html=True, check_dir=False),
    name="frontend",
)
