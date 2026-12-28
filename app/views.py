"""One set of filters and calculations for dashboard, workbook and report."""

import json
import threading
from collections import OrderedDict

import numpy as np
import pandas as pd

from . import db
from .analysis import backtest, compare
from .context import cross_section, seasonal
from .pipeline import latest

_MARKET_CACHE = OrderedDict()
_CACHE_LOCK = threading.Lock()
_MAX_CACHE = 8


def clear_cache():
    with _CACHE_LOCK:
        _MARKET_CACHE.clear()


def _market_bundle(con, run):
    key = (str(db.db_path()), run)
    with _CACHE_LOCK:
        cached = _MARKET_CACHE.get(key)
        if cached is not None:
            _MARKET_CACHE.move_to_end(key)
            return cached
    market = pd.read_sql(
        """SELECT c.day,c.code,c.adj,i.sector,i.kind FROM clean_quotes c
        JOIN instruments i ON c.run=i.run AND c.code=i.code
        WHERE c.run=? ORDER BY day""",
        con,
        params=(run,),
    )
    # Preserve sessions with only an index quote before selecting industries.
    sessions = pd.Index(market.day.unique(), name="day")
    market = market[market.kind != "指数"]
    bundle = {"market": market, "seasons": seasonal(market), "sessions": sessions}
    with _CACHE_LOCK:
        _MARKET_CACHE[key] = bundle
        _MARKET_CACHE.move_to_end(key)
        while len(_MARKET_CACHE) > _MAX_CACHE:
            _MARKET_CACHE.popitem(last=False)
    return bundle


def safe(data):
    if isinstance(data, dict):
        return {k: safe(v) for k, v in data.items()}
    if isinstance(data, list):
        return [safe(v) for v in data]
    if isinstance(data, (float, np.floating)) and not np.isfinite(data):
        return None
    if isinstance(data, np.generic):
        return data.item()
    return data


def _rows(con, sql, *params):
    return [dict(r) for r in con.execute(sql, params)]


def snapshot(run, con=None):
    if con is not None:
        if run:
            target = run
        else:
            last_row = con.execute(
                "SELECT run FROM jobs WHERE status='完成' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            target = last_row["run"] if last_row else None
        rows = _rows(con, "SELECT * FROM runs WHERE id=?", target)
    else:
        rows = db.query("SELECT * FROM runs WHERE id=?", run or latest())
    if not rows:
        raise ValueError("没有可用快照")
    info = rows[0]
    for field in ("summary", "quality", "config"):
        info[field] = json.loads(info[field])
    return info


def view(sector, start="", end="", run=0, code="", kind=""):
    with db.connect() as con:
        info = snapshot(run, con=con)
        run = info["id"]
        meta = _rows(
            con,
            "SELECT * FROM instruments WHERE run=? AND sector=? ORDER BY rowid",
            run,
            sector,
        )
        if len(meta) != 4:
            raise ValueError("请选择可用行业")
        codes = [r["code"] for r in meta]
        if (code and code not in codes) or kind not in ("", "ETF", "股票"):
            raise ValueError("无效的标的筛选")
        start = start or info["quality"]["first"]
        end = end or info["quality"]["last"]
        if start > end:
            raise ValueError("开始日期不能晚于结束日期")
        q = pd.read_sql(
            """SELECT c.*,i.name,i.kind FROM clean_quotes c JOIN instruments i
            ON i.run=c.run AND i.code=c.code WHERE c.run=? AND (i.sector=? OR i.kind='指数')
            AND c.day BETWEEN ? AND ? ORDER BY c.day,c.code""",
            con,
            params=(run, sector, start, end),
        )
        if q.empty:
            raise ValueError("所选范围没有交易记录")
        bundle = _market_bundle(con, run)
        market = bundle["market"]
        sessions = bundle["sessions"]
        models = _rows(
            con,
            "SELECT model,scores,enabled,settings FROM model_runs WHERE run=? ORDER BY rowid",
            run,
        )
        annual = _rows(
            con,
            "SELECT * FROM metrics WHERE run=? AND sector=? ORDER BY year,code",
            run,
            sector,
        )
        comparison = compare(
            q, codes, history=market[market.code.isin(codes)], sessions=sessions
        )
        dates = comparison["days"]
        pred = _rows(
            con,
            """SELECT f.* FROM forecasts f JOIN instruments i ON f.run=i.run AND f.code=i.code
            JOIN model_runs m ON m.run=f.run AND m.model=f.model AND m.enabled=1
            WHERE f.run=? AND i.sector=? AND f.day BETWEEN ? AND ? ORDER BY f.day""",
            run,
            sector,
            dates[0],
            dates[-1],
        )
    q = q[q.day.between(dates[0], dates[-1])]
    idx = q[q.kind == "指数"].set_index("day").adj.reindex(dates)
    first_valid = idx.first_valid_index()
    comparison["benchmark"] = (
        (idx / idx.loc[first_valid] * 100).tolist()
        if first_valid is not None and idx.loc[first_valid] > 0
        else [None] * len(dates)
    )
    etf, *stocks = comparison["metrics"]
    metrics = comparison["metrics"]
    for m in metrics:
        m["spread"] = m["gain"] - etf["gain"]
    median = float(np.median([m["gain"] for m in stocks]))
    leader = max(metrics, key=lambda m: m["gain"])
    findings = [
        f"{sector}样本中，{leader['name']}区间收益最高，为 {leader['gain']:.2f}%。三只个股收益中位数 {median:.2f}%，与行业 ETF 相差 {median - etf['gain']:+.2f} 个百分点。",
    ]
    if all(m["draw"] is not None for m in metrics):
        least = min(metrics, key=lambda m: m["draw"])
        findings.append(
            f"{least['name']}最大回撤最小，为 {least['draw']:.2f}%，比组内最大回撤低 {max(m['draw'] for m in metrics) - least['draw']:.2f} 个百分点。"
        )
    else:
        findings.append("存在交易日缺口，相关标的未报告最大回撤。")
    if end != dates[-1] or start != dates[0]:
        findings.append(f"已按共同收盘日对齐至 {dates[0]} 至 {dates[-1]}。")
    baseline = "历史基线"
    for m in models:
        m["scores"] = json.loads(m["scores"])
        settings=json.loads(m.pop("settings"))
        m["trees"] = None if m["model"] in ("历史基线","岭回归") else settings.get("trees")
        m["created"] = settings.get("created",info["created"])
    best = info["summary"]["selected"]
    scores = {m["model"]: m["scores"]["test"] for m in models}
    findings.append(
        f"全样本独立测试中，验证集选出的{best} MAE 为 {scores[best]['mae']:.2f} 个百分点，历史基线为 {scores[baseline]['mae']:.2f} 个百分点。"
    )
    records = q[q.kind != "指数"]
    if code:
        records = records[records.code == code]
    if kind:
        records = records[records.kind == kind]
    records = records.sort_values(["day", "code"], ascending=[False, True])
    return safe(
        {
            "info": info,
            "sector": sector,
            "meta": meta,
            "requested": [start, end],
            "filter_code": code,
            "filter_kind": kind,
            "comparison": comparison,
            "findings": findings,
            "annual": annual,
            "cross": cross_section(market, start, end),
            "seasons": bundle["seasons"],
            "models": models,
            "predictions": pred,
            "basket": backtest(q, codes[1:], codes[0], sessions=sessions),
            "records": records.to_dict("records"),
        }
    )
