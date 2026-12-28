"""Local single-worker HTTPS service. Run with python launch.py."""

import os
import re
import threading
import time
from collections import OrderedDict
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
import plotly
from fastapi import FastAPI, HTTPException, Response, Depends, Request, APIRouter
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import auth, backup, db, pipeline, security, source
from .analysis import SCALE
from .exports import csv_bytes, report, workbook
from .source import ROOT
from .universe import GROUPS, META, validate_custom_group
from .views import clear_cache, snapshot, view

_LOOKUP_CACHE = OrderedDict()
_LOOKUP_LOCK = threading.Lock()
_LOOKUP_TTL = 300
_CODE_RE = re.compile(r"^\d{6}$")


@asynccontextmanager
async def lifespan(app):
    db.init()
    auth.init()
    db.execute(
        "UPDATE jobs SET status='中断',finished=? WHERE status='运行中'", db.stamp()
    )
    stop = threading.Event()
    thread = threading.Thread(target=pipeline.schedule, args=(stop,), daemon=True)
    scheduled = threading.Thread(target=pipeline.backup_loop, args=(stop,), daemon=True)
    thread.start()
    scheduled.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=2)
        scheduled.join(timeout=5)


app = FastAPI(title="同行研析", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
app.include_router(auth.router)
private = APIRouter(dependencies=[Depends(auth.current)])
management = APIRouter(dependencies=[Depends(auth.admin)])


@app.middleware("http")
async def secure(request: Request, call_next):
    if request.url.scheme != "https":
        return JSONResponse({"detail":"请通过 launch.py 启动 HTTPS 服务"},status_code=400)
    origin = request.headers.get("origin")
    if request.method not in {"GET","HEAD"} and origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail":"仅支持同源操作"}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


app.add_middleware(TrustedHostMiddleware,allowed_hosts=["127.0.0.1","localhost"])


@app.exception_handler(RequestValidationError)
async def invalid(request:Request,exc):
    # Do not echo credentials or private preferences in validation responses.
    return JSONResponse({"detail":"参数无效，请检查输入格式、长度或数值范围"},status_code=422)


@private.get("/api/state")
def state():
    with db.connect() as con:
        jobs = [dict(r) for r in con.execute("SELECT * FROM jobs ORDER BY id DESC LIMIT 12")]
        runs = [dict(r) for r in con.execute("SELECT id,created,mode FROM runs ORDER BY id DESC")]
        events = [dict(r) for r in con.execute("SELECT * FROM events ORDER BY rowid DESC LIMIT 24")]
        latest_row = con.execute(
            "SELECT run FROM jobs WHERE status='完成' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        latest = latest_row["run"] if latest_row else None
        current = snapshot(latest, con=con) if latest else None
        if latest:
            inst = con.execute(
                "SELECT code,name,sector FROM instruments WHERE run=? ORDER BY rowid",
                (latest,),
            ).fetchall()
            sectors = list(dict.fromkeys(r["sector"] for r in inst if r["sector"] != "市场"))
            names = {r["code"]: r["name"] for r in inst}
        else:
            sectors = list(GROUPS)
            names = dict(zip(META.code, META.name))
    # Include names from configured custom groups so newly added symbols resolve immediately
    am = pipeline.active_meta()
    for code, name in zip(am.code, am.name):
        names.setdefault(code, name)
    mode = os.getenv("ETF_MODE", "market")
    return {
        "sectors": sectors or list(GROUPS),
        "names": names,
        "runs": runs,
        "current": current,
        "jobs": jobs,
        "events": events,
        "schedule": mode,
        "next": None if mode == "manual" else pipeline.next_run(),
    }


def _format_groups():
    custom = db.get_setting("custom_groups", {})
    if not isinstance(custom, dict):
        custom = {}

    def entry(sector, items, builtin):
        track, *members = items
        parsed = []
        for idx, m in enumerate(members):
            c, nm = m.split(maxsplit=1)
            parsed.append({"code": c, "name": nm, "kind": "ETF" if idx == 0 else "股票"})
        return {
            "sector": sector,
            "track": track,
            "etf": parsed[0],
            "stocks": parsed[1:],
            "builtin": builtin,
        }

    rows = [entry(k, v, True) for k, v in GROUPS.items()]
    for k, v in custom.items():
        if k not in GROUPS and isinstance(v, (list, tuple)) and len(v) == 5:
            rows.append(entry(k, v, False))
    return rows


class InstrumentInput(BaseModel):
    code: str
    name: str


class GroupSpec(BaseModel):
    sector: str
    track: str
    etf: InstrumentInput
    stocks: list[InstrumentInput] = Field(min_length=3, max_length=3)


@private.get("/api/groups")
def get_groups():
    return {"groups": _format_groups()}


@management.post("/api/groups")
def create_group(body: GroupSpec, actor=Depends(auth.admin)):
    if not pipeline.lock.acquire(timeout=0.2):
        raise HTTPException(409, "采集或恢复任务运行中，请稍后再修改行业池")
    try:
        current = pipeline.active_groups()
        try:
            sector, spec = validate_custom_group(
                body.sector,
                body.track,
                body.etf.code,
                body.etf.name,
                [(s.code, s.name) for s in body.stocks],
                current,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        custom = db.get_setting("custom_groups", {})
        if not isinstance(custom, dict):
            custom = {}
        custom[sector] = list(spec)
        db.set_setting("custom_groups", custom)
        auth.audit(
            actor["username"],
            actor["role"],
            "新增研究行业",
            sector,
            detail=f"ETF={body.etf.code}，个股={','.join(s.code.strip() for s in body.stocks)}",
        )
        return {"groups": _format_groups(), "created": sector}
    finally:
        pipeline.lock.release()


@management.delete("/api/groups/{sector}")
def delete_group(sector: str, actor=Depends(auth.admin)):
    if sector in GROUPS:
        raise HTTPException(400, "内置 5 个核心研究行业不可删除")
    if not pipeline.lock.acquire(timeout=0.2):
        raise HTTPException(409, "采集或恢复任务运行中，请稍后再修改行业池")
    try:
        custom = db.get_setting("custom_groups", {})
        if not isinstance(custom, dict) or sector not in custom:
            raise HTTPException(404, "自定义行业不存在")
        custom.pop(sector, None)
        db.set_setting("custom_groups", custom)
        auth.audit(actor["username"], actor["role"], "删除研究行业", sector)
        return {"groups": _format_groups(), "deleted": sector}
    finally:
        pipeline.lock.release()


def _load_symbol_series(code, days):
    """Prefer latest local snapshot for instant/offline response, otherwise fetch live with TTL cache."""
    end_day = source.now().strftime("%Y%m%d")
    start_iso = (source.now().date() - timedelta(days=int(days))).isoformat()
    with db.connect() as con:
        latest_row = con.execute(
            "SELECT run FROM jobs WHERE status='完成' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        latest_run = latest_row["run"] if latest_row else None
        if latest_run:
            inst = con.execute(
                "SELECT name,kind,sector FROM instruments WHERE run=? AND code=?",
                (latest_run, code),
            ).fetchone()
            if inst:
                last_row = con.execute(
                    "SELECT MAX(day) FROM clean_quotes WHERE run=? AND code=?",
                    (latest_run, code),
                ).fetchone()
                if last_row and last_row[0]:
                    anchor = date.fromisoformat(last_row[0])
                    snap_start = (anchor - timedelta(days=int(days))).isoformat()
                    rows = con.execute(
                        "SELECT day,price,adj,volume FROM clean_quotes WHERE run=? AND code=? AND day>=? ORDER BY day",
                        (latest_run, code, snap_start),
                    ).fetchall()
                    if len(rows) >= 2:
                        df = pd.DataFrame([dict(r) for r in rows])
                        return df, {
                            "code": code,
                            "name": inst["name"],
                            "kind": inst["kind"],
                            "sector": inst["sector"],
                            "origin": f"本地快照 #{latest_run}",
                        }
    cache_key = (code, end_day)
    with _LOOKUP_LOCK:
        cached = _LOOKUP_CACHE.get(cache_key)
        if cached and time.time() - cached[0] < _LOOKUP_TTL:
            _LOOKUP_CACHE.move_to_end(cache_key)
            df_full, info = cached[1]
        else:
            df_full, info = None, None
    if df_full is None:
        kind = "指数" if code == "000300" else ("ETF" if code[0] in "15" else "股票")
        try:
            df_full = source.fetch(code, kind, end_day)
        except Exception as exc:  # noqa: BLE001 - report upstream failure cleanly
            raise HTTPException(
                502, "行情源暂时不可用或代码无有效日线数据，请确认 6 位代码及网络连接"
            ) from exc
        am = pipeline.active_meta()
        hit = am[am.code == code]
        name = str(hit.iloc[0]["name"]) if not hit.empty else code
        info = {
            "code": code,
            "name": name,
            "kind": kind,
            "sector": str(hit.iloc[0]["sector"]) if not hit.empty else "外部标的",
            "origin": str(df_full["source"].iloc[0]) + "（在线快查）",
        }
        with _LOOKUP_LOCK:
            _LOOKUP_CACHE[cache_key] = (time.time(), (df_full, info))
            _LOOKUP_CACHE.move_to_end(cache_key)
            while len(_LOOKUP_CACHE) > 32:
                _LOOKUP_CACHE.popitem(last=False)
    df = df_full[df_full["day"] >= start_iso][["day", "price", "adj", "volume"]].copy()
    if len(df) < 2:
        raise HTTPException(404, f"代码 {code} 在所选区间内交易日不足两天")
    return df.reset_index(drop=True), info


def _lookup_metrics(df):
    adj = pd.to_numeric(df["adj"], errors="coerce")
    ret = adj.pct_change(fill_method=None)
    nav = adj / adj.iloc[0] * 100
    draw = (1 - nav / nav.cummax()) * 100
    last_ret = ret.iloc[-1]
    return {
        "first": str(df["day"].iloc[0]),
        "last": str(df["day"].iloc[-1]),
        "count": int(len(df)),
        "latest_price": float(df["price"].iloc[-1]),
        "daily": float(last_ret * 100) if pd.notna(last_ret) else None,
        "gain": float(nav.iloc[-1] - 100),
        "vol": float(ret.dropna().std() * SCALE * 100) if ret.dropna().size > 1 else None,
        "draw": float(draw.max()),
    }


@private.get("/api/lookup")
def lookup_symbol(code: str, compare: str = "", days: int = 365):
    code = (code or "").strip()
    compare = (compare or "").strip()
    if not _CODE_RE.match(code):
        raise HTTPException(422, "主代码必须为 6 位数字（例如 510300 或 600036）")
    if compare and not _CODE_RE.match(compare):
        raise HTTPException(422, "对比代码必须为 6 位数字")
    if compare == code:
        compare = ""
    safe_days = max(30, min(int(days), 1095))
    df1, info1 = _load_symbol_series(code, safe_days)
    series1 = df1.set_index("day")["adj"]
    result = {
        "primary": {**info1, "metrics": _lookup_metrics(df1)},
        "compare": None,
        "days": df1["day"].tolist(),
        "nav": {code: (series1 / series1.iloc[0] * 100).round(4).tolist()},
        "spread": None,
        "recent": [
            {
                "day": str(r["day"]),
                "price": float(r["price"]),
                "adj": float(r["adj"]),
                "volume": float(r["volume"]),
                "ret": float(ret_val * 100) if pd.notna(ret_val) else None,
            }
            for r, ret_val in list(
                zip(
                    df1.to_dict("records"),
                    pd.to_numeric(df1["adj"], errors="coerce").pct_change(fill_method=None),
                )
            )[-10:][::-1]
        ],
    }
    if compare:
        df2, info2 = _load_symbol_series(compare, safe_days)
        aligned = (
            pd.concat(
                [df1.set_index("day")["adj"].rename(code), df2.set_index("day")["adj"].rename(compare)],
                axis=1,
            )
            .dropna()
            .sort_index()
        )
        if len(aligned) >= 2:
            nav1 = aligned[code] / aligned[code].iloc[0] * 100
            nav2 = aligned[compare] / aligned[compare].iloc[0] * 100
            result["days"] = aligned.index.tolist()
            result["nav"] = {
                code: nav1.round(4).tolist(),
                compare: nav2.round(4).tolist(),
            }
            result["compare"] = {
                **info2,
                "metrics": _lookup_metrics(df2[df2["day"].isin(aligned.index)].reset_index(drop=True)),
            }
            result["primary"]["metrics"] = _lookup_metrics(
                df1[df1["day"].isin(aligned.index)].reset_index(drop=True)
            )
            result["spread"] = float(nav1.iloc[-1] - nav2.iloc[-1])
    return result


@management.post("/api/collect/{mode}")
def collect(mode: Literal["market", "demo"], trees: Literal["48", "80"] = "48", actor=Depends(auth.admin)):
    # Manual market refreshes request through today; automatic schedule stays at 18:00.
    end = source.now().strftime("%Y%m%d") if mode == "market" else None
    job = pipeline.launch(mode, trees=int(trees), end=end)
    if job is None:
        raise HTTPException(409, "已有采集任务运行中")
    auth.audit(
        actor["username"],
        actor["role"],
        "数据采集",
        f"#{job}",
        detail=f"模式={mode}，trees={trees}，截止={end or source.last_close()}",
    )
    return {"job": job, "requested_end": end or source.last_close()}


class ModelSpec(BaseModel):
    algorithm: Literal["极端随机树","随机森林","梯度提升"]
    trees: int = Field(ge=8,le=160)


@management.post("/api/models/{run}")
def register(run: int, body: ModelSpec, actor=Depends(auth.admin)):
    if not pipeline.lock.acquire(blocking=False):
        raise HTTPException(409, "已有任务运行中，请稍后再训练")
    try:
        res = pipeline.register(run, body.algorithm, body.trees)
        auth.audit(
            actor["username"],
            actor["role"],
            "注册模型",
            f"快照#{run} / {res['model']}",
            detail=f"trees={body.trees}，test_mae={res['test']['mae']:.4f}",
        )
        return res
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        pipeline.lock.release()


class Toggle(BaseModel):
    enabled: bool


class SettingsBody(BaseModel):
    watch: list[str] = Field(default_factory=list)
    threshold: float = Field(default=30, ge=1, le=300)


def pref_key(user,field):
    # Keep the original owner's settings compatible with pre-account backups.
    return field if user["id"] == 1 else f"user:{user['id']}:{field}"


@private.get("/api/settings")
def get_settings(user=Depends(auth.current)):
    return {
        "watch": db.get_setting(pref_key(user,"watch"), []),
        "threshold": db.get_setting(pref_key(user,"threshold"), 30),
    }


@private.get("/api/watchlist")
def get_watchlist(run: int = 0, user=Depends(auth.current)):
    codes = db.get_setting(pref_key(user, "watch"), [])
    if not codes:
        return {"run": None, "items": []}
    am = pipeline.active_meta()
    with db.connect() as con:
        target = run or (
            (con.execute("SELECT run FROM jobs WHERE status='完成' ORDER BY id DESC LIMIT 1").fetchone() or [None])[0]
        )
        items = []
        for code in codes:
            inst = (
                con.execute(
                    "SELECT code,name,sector,kind FROM instruments WHERE run=? AND code=?",
                    (target, code),
                ).fetchone()
                if target
                else None
            )
            if inst:
                m_name, m_sector, m_kind = inst["name"], inst["sector"], inst["kind"]
            else:
                meta_rows = am[am.code == code]
                if meta_rows.empty:
                    continue
                m = meta_rows.iloc[0]
                m_name, m_sector, m_kind = str(m["name"]), str(m["sector"]), str(m["kind"])
            row = (
                con.execute(
                    "SELECT day,price,ret,vol30 FROM clean_quotes WHERE run=? AND code=? ORDER BY day DESC LIMIT 1",
                    (target, code),
                ).fetchone()
                if target
                else None
            )
            items.append(
                {
                    "code": str(code),
                    "name": m_name,
                    "sector": m_sector,
                    "kind": m_kind,
                    "day": row["day"] if row else None,
                    "price": row["price"] if row else None,
                    "ret": row["ret"] * 100 if row and row["ret"] is not None else None,
                    "vol30": row["vol30"] * 100 if row and row["vol30"] is not None else None,
                }
            )
    return {"run": target, "items": items}


@private.get("/api/security-status")
def security_status(user=Depends(auth.current)):
    with db.connect() as con:
        rows = con.execute("SELECT value FROM settings").fetchall()
    encrypted = sum(1 for r in rows if str(r["value"]).startswith("enc:"))
    scheduled_items = (
        [b for b in backup.list_backups() if b.get("reason") == "scheduled"]
        if user["role"] == "admin"
        else []
    )
    return {
        "transport": "HTTPS (TLS)",
        "tls": security.tls_info(db.db_path()),
        "settings_encryption": {
            "algorithm": "Fernet (AES-128-CBC + HMAC-SHA256)",
            "total": len(rows),
            "encrypted": encrypted,
        },
        "auth": {
            "password_hash": "Argon2id",
            "session_digest": "SHA-256",
            "cookie": "__Host- / Secure / HttpOnly / SameSite=Strict",
            "ttl_hours": auth.TTL // 3600,
        },
        "backup_policy": {
            "auto": "每次采集完成后自动备份",
            "scheduled": "每日 20:00 后自动定时备份",
            "last_scheduled": scheduled_items[0]["created"] if scheduled_items else None,
        },
    }


@private.put("/api/settings")
def put_settings(body: SettingsBody, user=Depends(auth.current)):
    if not pipeline.lock.acquire(timeout=0.2):
        raise HTTPException(409, "采集或恢复任务运行中，请稍后再保存设置")
    try:
        cleaned = list(
            dict.fromkeys(str(c).strip() for c in body.watch if str(c).strip())
        )
        allowed_codes = set(META.code) | set(pipeline.active_meta().code)
        with db.connect() as con:
            allowed_codes |= {r[0] for r in con.execute("SELECT DISTINCT code FROM instruments")}
        if not set(cleaned).issubset(allowed_codes):
            raise HTTPException(422, "自选包含未知标的")
        db.set_settings({pref_key(user, "watch"): cleaned, pref_key(user, "threshold"): body.threshold})
        auth.audit(
            user["username"],
            user["role"],
            "更新偏好",
            f"自选 {len(cleaned)} 只",
            detail=f"预警阈值={body.threshold}%",
        )
        return {"watch": cleaned, "threshold": body.threshold}
    finally:
        pipeline.lock.release()


@management.get("/api/backups")
def backups_list():
    return backup.list_backups()


@management.post("/api/backups")
def backups_create(actor=Depends(auth.admin)):
    if not pipeline.lock.acquire(blocking=False):
        raise HTTPException(409, "采集任务运行中，请稍后再备份")
    try:
        meta = backup.create_backup(reason="manual")
        auth.audit(
            actor["username"],
            actor["role"],
            "手动备份",
            meta["name"],
            detail=f"快照={meta['runs']}，校验={meta['integrity']}",
        )
        return meta
    finally:
        pipeline.lock.release()


@management.post("/api/backups/{name}/restore")
def backups_restore(name: str, actor=Depends(auth.admin)):
    if not pipeline.lock.acquire(blocking=False):
        raise HTTPException(409, "采集任务运行中，请稍后再恢复备份")
    try:
        res = backup.restore_backup(name, on_restored=clear_cache)
        auth.audit(
            actor["username"],
            actor["role"],
            "恢复备份",
            name,
            detail=f"快照={res['runs']}，校验={res['integrity']}",
        )
        return res
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    finally:
        pipeline.lock.release()


@private.get("/api/dictionary")
def get_dictionary():
    return backup.dictionary()


@management.put("/api/models/{run}/{model}")
def toggle(run: int, model: str, body: Toggle, actor=Depends(auth.admin)):
    if not pipeline.lock.acquire(timeout=0.2):
        raise HTTPException(409, "采集或恢复任务运行中，请稍后再操作模型")
    try:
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
        auth.audit(
            actor["username"],
            actor["role"],
            "切换模型状态",
            f"快照#{run} / {model}",
            detail="启用" if body.enabled else "停用",
        )
        return body
    finally:
        pipeline.lock.release()


def _parse_date(value: str, label: str) -> str:
    text = (value or "").strip()
    if not text:
        return ""
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise HTTPException(422, f"{label}格式应为 YYYY-MM-DD") from exc


@private.get("/api/compare")
def compare_snapshots(before:int,after:int):
    if before == after:
        raise HTTPException(422,"请选择两个不同快照")
    with db.connect() as con:
        con.execute("BEGIN")
        try:
            a,b = [snapshot(i,con=con) for i in (before,after) if i>0]
        except ValueError as exc:
            raise HTTPException(404,"快照不存在") from exc
        if a["mode"] != b["mode"]:
            raise HTTPException(422,"请对比同一数据来源的快照")
        counts = dict(con.execute("""WITH combined AS (
            SELECT code,day,price,adj,volume,1 AS side FROM clean_quotes WHERE run=?
            UNION ALL SELECT code,day,price,adj,volume,2 FROM clean_quotes WHERE run=?
        ) SELECT change,COUNT(*) FROM (
            SELECT CASE WHEN MAX(side)=1 THEN 'removed' WHEN MIN(side)=2 THEN 'added'
                WHEN MIN(price) IS NOT MAX(price) OR MIN(adj) IS NOT MAX(adj)
                OR MIN(volume) IS NOT MAX(volume) THEN 'revised' ELSE 'same' END AS change
            FROM combined GROUP BY code,day
        ) GROUP BY change""",(before,after)))
    return {k:counts.get(k,0) for k in ("added","removed","revised","same")}


@private.get("/api/view")
def dashboard(
    sector: str = "银行",
    start: str = "",
    end: str = "",
    run: int = 0,
    code: str = "",
    kind: str = "",
    export: Literal["", "csv", "xlsx", "docx"] = "",
):
    start_day = _parse_date(start, "开始日期")
    end_day = _parse_date(end, "结束日期")
    try:
        v = view(sector, start_day, end_day, run, code, kind)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not export:
        return v
    comp = v.get("comparison") or {}
    if export in ("xlsx", "csv") and not v.get("records"):
        raise HTTPException(422, "明细筛选没有匹配记录")
    if export == "docx" and (
        not v.get("records") or not comp.get("days") or not comp.get("metrics")
    ):
        raise HTTPException(422, "当前筛选区间没有可导出的分析结果")
    lead_code = (v.get("meta") or [{}])[0].get("code", "export")
    filename = f"research-{v['info']['id']}-{lead_code}.{export}"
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


app.include_router(private)
app.include_router(management)


@app.get("/plotly.js")
def plotly_js():
    return FileResponse(
        Path(plotly.__file__).parent / "package_data/plotly.min.js",
        media_type="text/javascript",
        headers={"Cache-Control": "public, max-age=86400"},
    )


app.mount(
    "/",
    StaticFiles(directory=ROOT / "frontend", html=True, check_dir=False),
    name="frontend",
)
